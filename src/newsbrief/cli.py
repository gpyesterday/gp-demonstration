import argparse
import os
import sys
from pathlib import Path

from .analyzer import analyze_articles
from .feeds import collect_articles
from .report import render_report


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="newsbrief",
        description="Collect RSS news, analyze it with AI, and export a Markdown report.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser("run", help="create a news briefing")
    run_parser.add_argument("--topic", required=True, help="your topic of interest")
    run_parser.add_argument(
        "--feed", action="append", required=True, help="RSS or Atom feed URL (repeatable)"
    )
    run_parser.add_argument(
        "--output", default="news-report.md", help="report path (default: news-report.md)"
    )
    run_parser.add_argument(
        "--limit", type=int, default=20, help="maximum number of articles (default: 20)"
    )
    run_parser.add_argument("--model", default=os.getenv("OPENAI_MODEL"))
    run_parser.add_argument(
        "--base-url",
        default=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        help="OpenAI-compatible API base URL (or set OPENAI_BASE_URL)",
    )
    run_parser.add_argument(
        "--timeout", type=float, default=15, help="feed request timeout in seconds"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.limit < 1:
        parser.error("--limit must be greater than zero")
    if args.timeout <= 0:
        parser.error("--timeout must be greater than zero")

    try:
        articles, failures = collect_articles(args.feed, args.limit, args.timeout)
        for failure in failures:
            print(f"Warning: {failure}", file=sys.stderr)
        if failures and len(failures) == len(args.feed):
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
        report_path = Path(args.output)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            render_report(args.topic, articles, analysis), encoding="utf-8"
        )
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print(f"Report written to {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
