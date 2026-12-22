import base64
import csv
import json
import os
import tempfile
import unittest
from pathlib import Path
from urllib.error import URLError
from unittest.mock import patch

from newsbrief.analyzer import analyze_articles
from newsbrief.cli import _build_parser, _load_dotenv, main
from newsbrief.feeds import DEFAULT_FEEDS, collect_articles, fetch_feed, parse_feed
from newsbrief.models import Article, stable_article_id
from newsbrief.report import render_report
from newsbrief.storage import clean_articles, filter_articles, load_articles, save_articles


class ParseFeedTests(unittest.TestCase):
    def test_parses_atom_and_strips_html(self) -> None:
        data = b"""<?xml version="1.0"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <title>Example News</title>
          <entry>
            <title>Update &amp; analysis</title>
            <link href="https://example.test/story" rel="alternate"/>
            <published>2026-12-22T09:00:00Z</published>
            <summary>&lt;p&gt;First &lt;b&gt;story&lt;/b&gt;&lt;/p&gt;</summary>
            <content>Full article body</content>
            <category term="Technology"/>
          </entry>
        </feed>"""

        articles = parse_feed(data, "https://example.test/feed.xml")

        self.assertEqual(len(articles), 1)
        self.assertEqual(articles[0].source, "Example News")
        self.assertEqual(articles[0].title, "Update & analysis")
        self.assertEqual(articles[0].body, "Full article body")
        self.assertEqual(articles[0].link, "https://example.test/story")
        self.assertEqual(articles[0].categories, ("Technology",))

    def test_missing_feed_title_uses_host_instead_of_article_title(self) -> None:
        data = b"""<rss><channel><item>
          <title>Story title</title><link>https://example.test/story</link>
        </item></channel></rss>"""

        articles = parse_feed(data, "https://example.test/rss")

        self.assertEqual(articles[0].source, "example.test")

    def test_rss_content_becomes_body_without_looking_pre_summarized(self) -> None:
        data = b"""<rss><channel><title>Example</title><item>
          <title>Story</title><link>https://example.test/story</link>
          <description>News body text</description>
        </item></channel></rss>"""

        article = parse_feed(data, "https://example.test/feed")[0]

        self.assertEqual(article.body, "News body text")
        self.assertEqual(article.summary, "")


class FeedCollectionTests(unittest.TestCase):
    @patch("newsbrief.feeds.urlopen")
    def test_collection_archives_raw_response_and_metadata(self, urlopen_mock) -> None:
        payload = b"""<rss><channel><title>Example News</title><item>
          <title>Headline</title><link>https://example.test/story</link>
        </item></channel></rss>"""
        response = unittest.mock.MagicMock()
        response.__enter__.return_value.read.return_value = payload
        urlopen_mock.return_value = response
        with tempfile.TemporaryDirectory() as directory:
            articles, failures = collect_articles(
                ["https://example.test/feed.xml"],
                limit=10,
                timeout=3.5,
                raw_dir=directory,
            )
            records = list(Path(directory).glob("*.json"))
            record = json.loads(records[0].read_text(encoding="utf-8"))

        self.assertEqual(failures, [])
        self.assertEqual(articles[0].title, "Headline")
        self.assertEqual(urlopen_mock.call_args.kwargs["timeout"], 3.5)
        self.assertEqual(
            record["source"],
            {
                "name": "Example News",
                "url": "https://example.test/feed.xml",
            },
        )
        self.assertEqual(record["collection_method"], "HTTP GET")
        self.assertEqual(base64.b64decode(record["raw_data_base64"]), payload)
        self.assertTrue(record["collected_at"].endswith("+00:00"))

    @patch("newsbrief.feeds.urlopen", side_effect=URLError("request timed out"))
    def test_feed_request_errors_are_reported(self, urlopen_mock) -> None:
        with self.assertRaisesRegex(ValueError, "Unable to read RSS feed"):
            fetch_feed("https://example.test/feed.xml", timeout=2)
        self.assertEqual(urlopen_mock.call_args.kwargs["timeout"], 2)


class ReportTests(unittest.TestCase):
    def test_report_contains_analysis_sources_and_source_counts(self) -> None:
        article = Article(
            "A headline", "https://example.test/a", "Example", "Today", "Short summary"
        )

        report = render_report("Technology", [article], "Key finding [1].")

        self.assertIn("# NewsBrief: Technology", report)
        self.assertIn("Example: `####################` 1", report)
        self.assertIn("Key finding [1].", report)
        self.assertIn("[A headline](https://example.test/a)", report)


class AnalyzerTests(unittest.TestCase):
    @patch("newsbrief.analyzer.urlopen")
    def test_sends_topic_and_returns_chat_completion(self, urlopen_mock) -> None:
        response = unittest.mock.MagicMock()
        response.__enter__.return_value.read.return_value = (
            b'{"choices":[{"message":{"content":"Briefing"}}]}'
        )
        urlopen_mock.return_value = response
        article = Article(
            "Headline",
            "https://example.test/a",
            "Example",
            "",
            "",
            body="Full article body",
        )

        result = analyze_articles("climate", [article], "secret", "test-model")

        request = urlopen_mock.call_args.args[0]
        self.assertEqual(result, "Briefing")
        self.assertEqual(request.full_url, "https://api.openai.com/v1/chat/completions")
        self.assertIn(b"climate", request.data)

    @patch("newsbrief.analyzer.urlopen")
    def test_summary_uses_summary_specific_instruction(self, urlopen_mock) -> None:
        response = unittest.mock.MagicMock()
        response.__enter__.return_value.read.return_value = (
            b'{"choices":[{"message":{"content":"Summary"}}]}'
        )
        urlopen_mock.return_value = response
        article = Article(
            "Headline",
            "https://example.test/a",
            "Example",
            "",
            "",
            body="Full article body",
        )

        analyze_articles("climate", [article], "secret", "test-model", task="summary")

        payload = json.loads(urlopen_mock.call_args.args[0].data)
        self.assertIn("핵심 요약", payload["messages"][0]["content"])
        self.assertIn("Full article body", payload["messages"][1]["content"])


class CliTests(unittest.TestCase):
    def test_fetch_defaults_to_yonhap_feeds_and_raw_directory(self) -> None:
        args = _build_parser().parse_args(["fetch"])

        self.assertIsNone(args.feed)
        self.assertEqual(
            list(DEFAULT_FEEDS),
            [
                "https://www.yna.co.kr/rss/news.xml",
                "https://www.yna.co.kr/rss/sports.xml",
            ],
        )
        self.assertEqual(args.raw_dir, "raw")

    def test_clean_defaults_to_separate_store_and_skip_duplicates(self) -> None:
        args = _build_parser().parse_args(["clean"])

        self.assertEqual(args.output, "clean/news-articles-clean.json")
        self.assertEqual(args.duplicate_policy, "skip")

    def test_parser_exposes_pipeline_subcommands(self) -> None:
        parser = _build_parser()
        for command in ("fetch", "clean", "summarize", "analyze", "report", "export"):
            with self.subTest(command=command):
                args = parser.parse_args(
                    [command, "--feed", "https://example.test/feed"]
                    if command == "fetch"
                    else (
                        [command, "--topic", "climate"]
                        if command in {"summarize", "analyze"}
                        else (
                            [command, "--topic", "climate"]
                            if command == "report"
                            else [command]
                        )
                    )
                )
                self.assertEqual(args.command, command)

    def test_summarize_options_select_article_sets(self) -> None:
        parser = _build_parser()

        self.assertEqual(
            parser.parse_args(["summarize", "--topic", "climate", "--all"]).selection,
            "all",
        )
        self.assertEqual(
            parser.parse_args(
                ["summarize", "--topic", "climate", "--unsummarized"]
            ).selection,
            "unsummarized",
        )
        self.assertEqual(
            parser.parse_args(
                ["summarize", "--topic", "climate", "--id", "abc", "--id", "def"]
            ).article_ids,
            ["abc", "def"],
        )

    def test_summarize_skips_existing_and_continues_after_api_failure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "articles.json"
            output = root / "summaries.txt"
            save_articles(
                source,
                [
                    Article("Already done", "https://example.test/1", "Example", "", "Saved"),
                    Article("Will work", "https://example.test/2", "Example", "", ""),
                    Article("Will fail", "https://example.test/3", "Example", "", ""),
                ],
            )
            with patch.dict(
                "os.environ",
                {"OPENAI_API_KEY": "test-key", "OPENAI_MODEL": "test-model"},
            ), patch(
                "newsbrief.cli.analyze_articles",
                side_effect=["New summary", ValueError("temporary API failure")],
            ) as analyze_mock:
                result = main(
                    [
                        "summarize",
                        "--topic",
                        "climate",
                        "--input",
                        str(source),
                        "--output",
                        str(output),
                    ]
                )
            saved = load_articles(source)
            saved_summaries = [article.summary for article in saved]
            output_content = output.read_text(encoding="utf-8")

        self.assertEqual(result, 0)
        self.assertEqual(analyze_mock.call_count, 2)
        self.assertEqual(saved_summaries, ["Saved", "New summary", ""])
        self.assertEqual(output_content, "New summary\n")

    def test_dotenv_loads_secrets_without_overriding_environment(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / ".env"
            env_file.write_text(
                'OPENAI_API_KEY="from-file"\nOPENAI_MODEL=test-model\n',
                encoding="utf-8",
            )
            with patch.dict("os.environ", {"OPENAI_API_KEY": "from-environment"}, clear=True):
                _load_dotenv(env_file)
                self.assertEqual(
                    os.environ["OPENAI_API_KEY"],
                    "from-environment",
                )
                self.assertEqual(os.environ["OPENAI_MODEL"], "test-model")

    def test_clean_normalizes_required_and_optional_fields(self) -> None:
        articles = [
            Article(
                "  Headline \n with   spaces ",
                " https://example.test/story#section ",
                " Example \n News ",
                "Mon, 22 Dec 2026 09:00:00 GMT",
                " Summary\n with   spaces ",
                ("  Climate  ", "   "),
            ),
            Article("", "https://example.test/missing-title", "Example", "2026-12-22", ""),
            Article("Missing date", "https://example.test/missing-date", "Example", "", ""),
            Article("Bad link", "not a URL", "Example", "2026-12-22", ""),
            Article("Bad date", "https://example.test/bad-date", "Example", "not a date", ""),
        ]

        cleaned = clean_articles(articles)

        self.assertEqual(
            cleaned,
            [
                Article(
                    "Headline with spaces",
                    "https://example.test/story#section",
                    "Example News",
                    "2026-12-22",
                    "Summary with spaces",
                    ("Climate",),
                    id=stable_article_id("https://example.test/story#section"),
                )
            ],
        )

    def test_clean_duplicate_policy_can_upsert_latest_article(self) -> None:
        original = Article(
            "First title", "https://example.test/story", "Example", "2026-12-21", "First"
        )
        updated = Article(
            "Updated title",
            "https://EXAMPLE.test/story/#section",
            "Example",
            "2026-12-22",
            "Updated",
        )

        skipped = clean_articles([original, updated])
        upserted = clean_articles([original, updated], duplicate_policy="upsert")

        self.assertEqual(skipped[0].title, "First title")
        self.assertEqual(len(upserted), 1)
        self.assertEqual(upserted[0].title, "Updated title")
        self.assertEqual(upserted[0].published, "2026-12-22")

    def test_clean_command_handles_missing_json_fields(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "raw.json"
            output = root / "clean" / "articles.json"
            source.write_text(
                json.dumps(
                    [
                        {
                            "title": "  Valid headline ",
                            "link": "https://example.test/story",
                            "published": "2026-12-22T09:00:00Z",
                        },
                        {
                            "title": None,
                            "link": "https://example.test/missing-title",
                            "published": "2026-12-22",
                        },
                    ]
                ),
                encoding="utf-8",
            )

            result = main(["clean", "--input", str(source), "--output", str(output)])

            self.assertEqual(result, 0)
            cleaned = load_articles(output)
        self.assertEqual(
            cleaned,
            [
                Article(
                    "Valid headline",
                    "https://example.test/story",
                    "",
                    "2026-12-22",
                    "",
                    id=stable_article_id("https://example.test/story"),
                )
            ],
        )

    def test_clean_and_export_filter_saved_articles(self) -> None:
        article = Article(
            "Climate update",
            "https://example.test/story",
            "Example",
            "Mon, 22 Dec 2026 09:00:00 GMT",
            "A short update",
            ("Climate",),
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "articles.json"
            cleaned = root / "cleaned.json"
            csv_output = root / "export.csv"
            save_articles(source, [article, article])

            self.assertEqual(
                main(["clean", "--input", str(source), "--output", str(cleaned)]),
                0,
            )
            self.assertEqual(len(load_articles(cleaned)), 1)
            self.assertEqual(
                main(
                    [
                        "export",
                        "--input",
                        str(cleaned),
                        "--output",
                        str(csv_output),
                        "--format",
                        "csv",
                        "--category",
                        "climate",
                        "--date",
                        "2026-12-22",
                    ]
                ),
                0,
            )
            with csv_output.open(encoding="utf-8", newline="") as file:
                exported = list(csv.DictReader(file))
            self.assertEqual(exported[0]["title"], "Climate update")
            self.assertEqual(exported[0]["categories"], "Climate")

    def test_article_json_without_categories_remains_compatible(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "legacy.json"
            path.write_text(
                json.dumps(
                    [
                        {
                            "title": "Headline",
                            "link": "https://example.test/",
                            "source": "Example",
                            "published": "2026-12-22T09:00:00Z",
                            "summary": "",
                        }
                    ]
                ),
                encoding="utf-8",
            )
            articles = load_articles(path)
        self.assertEqual(articles[0].categories, ())
        self.assertEqual(
            len(filter_articles(articles, date="2026-12-22")),
            1,
        )

    def test_legacy_feed_summary_is_migrated_to_body(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "legacy.json"
            path.write_text(
                json.dumps(
                    [
                        {
                            "title": "Headline",
                            "link": "https://example.test/story",
                            "summary": "Old RSS excerpt",
                        }
                    ]
                ),
                encoding="utf-8",
            )

            article = load_articles(path)[0]

        self.assertEqual(article.body, "Old RSS excerpt")
        self.assertEqual(article.summary, "")


if __name__ == "__main__":
    unittest.main()
