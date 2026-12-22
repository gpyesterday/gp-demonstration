import argparse
import csv
import logging
import os
import re
import sys
from datetime import date
from io import StringIO
from pathlib import Path

from .analyzer import analyze_articles
from .feeds import DEFAULT_FEEDS, collect_articles
from .models import Article
from .report import render_report
from .storage import clean_articles, filter_articles, load_articles, save_articles

DEFAULT_CLEAN_OUTPUT = "clean/news-articles-clean.json"
LOGGER = logging.getLogger(__name__)


def _positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be an integer") from error
    if number < 1:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return number


def _positive_float(value: str) -> float:
    try:
        number = float(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be a number") from error
    if number <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return number


def _iso_date(value: str) -> str:
    try:
        parsed = date.fromisoformat(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must use YYYY-MM-DD format") from error
    if parsed.isoformat() != value:
        raise argparse.ArgumentTypeError("must use YYYY-MM-DD format")
    return value


def _add_filter_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--category", help="keep articles with this feed category")
    parser.add_argument("--date", type=_iso_date, help="keep articles published on YYYY-MM-DD")
    parser.add_argument("--limit", type=_positive_int, help="maximum number of articles")


def _add_ai_options(parser: argparse.ArgumentParser, output: str) -> None:
    parser.add_argument("--input", default=DEFAULT_CLEAN_OUTPUT, help="article JSON file")
    parser.add_argument("--output", default=output, help="text output path")
    parser.add_argument("--topic", required=True, help="topic of interest")
    parser.add_argument("--model", default=os.getenv("OPENAI_MODEL"))
    parser.add_argument(
        "--base-url",
        default=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        help="OpenAI-compatible API base URL (or set OPENAI_BASE_URL)",
    )
    parser.add_argument(
        "--timeout", type=_positive_float, default=60, help="API request timeout in seconds"
    )
    _add_filter_options(parser)


def _load_dotenv(path: str | Path = ".env") -> None:
    env_file = Path(path)
    if not env_file.is_file():
        return
    for line_number, raw_line in enumerate(
        env_file.read_text(encoding="utf-8").splitlines(), start=1
    ):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        name, separator, value = line.partition("=")
        name = name.strip()
        if not separator or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            raise ValueError(f"Invalid .env entry on line {line_number}.")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        os.environ.setdefault(name, value)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="newsbrief",
        description="Collect RSS news, analyze it with AI, and export reports.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    fetch_parser = subparsers.add_parser("fetch", help="fetch RSS/Atom articles into JSON")
    fetch_parser.add_argument(
        "--feed",
        action="append",
        help="RSS or Atom feed URL (repeatable; defaults to Yonhap news and sports)",
    )
    fetch_parser.add_argument("--output", default="news-articles.json", help="article JSON path")
    fetch_parser.add_argument("--raw-dir", default="raw", help="directory for raw feed records")
    fetch_parser.add_argument("--limit", type=_positive_int, default=20)
    fetch_parser.add_argument("--timeout", type=_positive_float, default=15)

    clean_parser = subparsers.add_parser(
        "clean", help="validate, normalize, deduplicate, and filter an article JSON file"
    )
    clean_parser.add_argument("--input", default="news-articles.json", help="article JSON file")
    clean_parser.add_argument("--output", default=DEFAULT_CLEAN_OUTPUT, help="cleaned JSON path")
    clean_parser.add_argument(
        "--duplicate-policy",
        choices=("skip", "upsert"),
        default="skip",
        help="keep the first duplicate URL (skip) or replace it with the latest (upsert)",
    )
    _add_filter_options(clean_parser)

    summarize_parser = subparsers.add_parser("summarize", help="generate an AI article summary")
    _add_ai_options(summarize_parser, "news-summary.txt")
    summarize_selection = summarize_parser.add_mutually_exclusive_group()
    summarize_selection.add_argument(
        "--all", dest="selection", action="store_const", const="all",
        help="summarize all selected articles, including already summarized ones",
    )
    summarize_selection.add_argument(
        "--id", dest="article_ids", action="append", metavar="ID",
        help="summarize the article with this ID (repeatable)",
    )
    summarize_selection.add_argument(
        "--unsummarized", dest="selection", action="store_const", const="unsummarized",
        help="summarize only articles without a saved summary (the default)",
    )

    analyze_parser = subparsers.add_parser("analyze", help="generate an AI news analysis")
    _add_ai_options(analyze_parser, "news-analysis.txt")

    report_parser = subparsers.add_parser("report", help="render a Markdown report from saved files")
    report_parser.add_argument(
        "--input", default=DEFAULT_CLEAN_OUTPUT, help="article JSON file"
    )
    report_parser.add_argument("--analysis", default="news-analysis.txt", help="analysis text file")
    report_parser.add_argument("--topic", required=True, help="report topic")
    report_parser.add_argument("--output", default="news-report.md", help="Markdown report path")
    _add_filter_options(report_parser)

    export_parser = subparsers.add_parser("export", help="export articles as JSON, CSV, or Markdown")
    export_parser.add_argument(
        "--input", default=DEFAULT_CLEAN_OUTPUT, help="article JSON file"
    )
    export_parser.add_argument("--output", default="news-export.json", help="export path")
    export_parser.add_argument(
        "--format", choices=("json", "csv", "markdown"), default="json", help="export format"
    )
    _add_filter_options(export_parser)

    run_parser = subparsers.add_parser("run", help="fetch, analyze, and report in one step")
    run_parser.add_argument("--topic", required=True, help="your topic of interest")
    run_parser.add_argument(
        "--feed",
        action="append",
        help="RSS or Atom feed URL (repeatable; defaults to Yonhap news and sports)",
    )
    run_parser.add_argument(
        "--output", default="news-report.md", help="report path (default: news-report.md)"
    )
    run_parser.add_argument("--raw-dir", default="raw", help="directory for raw feed records")
    run_parser.add_argument("--limit", type=_positive_int, default=20)
    run_parser.add_argument("--model", default=os.getenv("OPENAI_MODEL"))
    run_parser.add_argument(
        "--base-url",
        default=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        help="OpenAI-compatible API base URL (or set OPENAI_BASE_URL)",
    )
    run_parser.add_argument("--timeout", type=_positive_float, default=15)
    return parser


def _write_text(path: str, content: str) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")


def _selected_articles(args: argparse.Namespace) -> list[Article]:
    return filter_articles(
        load_articles(args.input),
        category=args.category,
        date=args.date,
        limit=args.limit,
    )


def _export_articles(
    path: str, format_name: str, articles: list[Article]
) -> None:
    if format_name == "json":
        save_articles(path, articles)
        return

    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    if format_name == "csv":
        buffer = StringIO(newline="")
        fields = ("id", "title", "link", "source", "published", "summary", "categories")
        writer = csv.DictWriter(buffer, fieldnames=fields)
        writer.writeheader()
        for article in articles:
            writer.writerow(
                {
                    "id": article.id,
                    "title": article.title,
                    "link": article.link,
                    "source": article.source,
                    "published": article.published,
                    "summary": article.summary,
                    "categories": "; ".join(article.categories),
                }
            )
        content = buffer.getvalue()
    else:
        lines = ["# NewsBrief articles", ""]
        for article in articles:
            published = f" — {article.published}" if article.published else ""
            categories = (
                f" ({', '.join(article.categories)})" if article.categories else ""
            )
            lines.append(
                f"- ID `{article.id}` — [{article.title}]({article.link}) — {article.source}"
                f"{published}{categories}"
            )
            if article.summary:
                lines.append(f"  {article.summary}")
        content = "\n".join(lines) + "\n"
    output.write_text(content, encoding="utf-8")


def _run(args: argparse.Namespace) -> int:
    if args.command == "fetch":
        feed_urls = args.feed or list(DEFAULT_FEEDS)
        articles, failures = collect_articles(
            feed_urls, args.limit, args.timeout, raw_dir=args.raw_dir
        )
        for failure in failures:
            print(f"Warning: {failure}", file=sys.stderr)
        if failures and len(failures) == len(feed_urls):
            raise ValueError("All RSS feeds failed; check the feed URLs and try again.")
        if not articles:
            raise ValueError("No articles were collected from the supplied feeds.")
        save_articles(args.output, articles)
        print(f"Fetched {len(articles)} articles to {args.output}")
        return 0

    if args.command == "clean":
        articles = clean_articles(
            filter_articles(
                load_articles(args.input),
                category=args.category,
                date=args.date,
            ),
            duplicate_policy=args.duplicate_policy,
        )
        if args.limit is not None:
            articles = articles[: args.limit]
        if not articles:
            raise ValueError("No articles remain after cleaning and filtering.")
        save_articles(args.output, articles)
        print(f"Saved {len(articles)} cleaned articles to {args.output}")
        return 0

    if args.command in {"summarize", "analyze"}:
        articles = _selected_articles(args)
        if not articles:
            raise ValueError("No articles match the selected filters.")
        if args.command == "summarize":
            if args.article_ids:
                available = {article.id: article for article in articles}
                missing = [
                    article_id
                    for article_id in args.article_ids
                    if article_id not in available
                ]
                if missing:
                    raise ValueError(f"Unknown article ID(s): {', '.join(missing)}")
                articles = [available[article_id] for article_id in args.article_ids]
            elif args.selection != "all":
                articles = [article for article in articles if not article.summary.strip()]
            if not articles:
                print("No unsummarized articles to process.")
                return 0
            if not os.getenv("OPENAI_API_KEY"):
                raise ValueError("OPENAI_API_KEY is not set; configure it in .env or the environment.")
            if not (args.model or ""):
                raise ValueError("Set OPENAI_MODEL in .env or provide --model.")

            updated = {article.id: article for article in load_articles(args.input)}
            succeeded = 0
            for article in articles:
                try:
                    summary = analyze_articles(
                        topic=args.topic,
                        articles=[article],
                        api_key=os.environ["OPENAI_API_KEY"],
                        model=args.model or "",
                        base_url=args.base_url,
                        timeout=args.timeout,
                        task="summary",
                    )
                except ValueError as error:
                    LOGGER.warning(
                        "Skipping article %s (%s): %s",
                        article.id,
                        article.title,
                        error,
                    )
                    continue
                updated[article.id] = Article(
                    title=article.title,
                    link=article.link,
                    source=article.source,
                    published=article.published,
                    summary=summary,
                    categories=article.categories,
                    id=article.id,
                    body=article.body,
                )
                succeeded += 1
            save_articles(args.input, list(updated.values()))
            _write_text(
                args.output,
                "\n\n".join(
                    updated[article.id].summary
                    for article in articles
                    if updated[article.id].summary
                )
                + "\n",
            )
            print(f"Summarized {succeeded} articles; skipped {len(articles) - succeeded}.")
            return 0

        result = analyze_articles(
            topic=args.topic,
            articles=articles,
            api_key=os.getenv("OPENAI_API_KEY", ""),
            model=args.model or "",
            base_url=args.base_url,
            timeout=args.timeout,
            task="summary" if args.command == "summarize" else "analysis",
        )
        _write_text(args.output, result + "\n")
        print(f"Saved {args.command} to {args.output}")
        return 0

    if args.command == "report":
        articles = _selected_articles(args)
        if not articles:
            raise ValueError("No articles match the selected filters.")
        analysis = Path(args.analysis).read_text(encoding="utf-8")
        _write_text(args.output, render_report(args.topic, articles, analysis))
        print(f"Report written to {args.output}")
        return 0

    if args.command == "export":
        articles = _selected_articles(args)
        _export_articles(args.output, args.format, articles)
        print(f"Exported {len(articles)} articles to {args.output}")
        return 0

    if args.command == "run":
        feed_urls = args.feed or list(DEFAULT_FEEDS)
        articles, failures = collect_articles(
            feed_urls, args.limit, args.timeout, raw_dir=args.raw_dir
        )
        for failure in failures:
            print(f"Warning: {failure}", file=sys.stderr)
        if failures and len(failures) == len(feed_urls):
            raise ValueError("All RSS feeds failed; check the feed URLs and try again.")
        if not articles:
            raise ValueError("No articles were collected from the supplied feeds.")
        analysis = analyze_articles(
            topic=args.topic,
            articles=articles,
            api_key=os.getenv("OPENAI_API_KEY", ""),
            model=args.model or "",
            base_url=args.base_url,
            timeout=max(args.timeout, 60),
        )
        _write_text(args.output, render_report(args.topic, articles, analysis))
        print(f"Report written to {args.output}")
        return 0

    raise ValueError(f"Unsupported command: {args.command}")


def main(argv: list[str] | None = None) -> int:
    try:
        _load_dotenv()
        logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
        parser = _build_parser()
        args = parser.parse_args(argv)
        return _run(args)
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
