import unittest
from unittest.mock import patch

from newsbrief.analyzer import analyze_articles
from newsbrief.feeds import parse_feed
from newsbrief.models import Article
from newsbrief.report import render_report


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
          </entry>
        </feed>"""

        articles = parse_feed(data, "https://example.test/feed.xml")

        self.assertEqual(len(articles), 1)
        self.assertEqual(articles[0].source, "Example News")
        self.assertEqual(articles[0].title, "Update & analysis")
        self.assertEqual(articles[0].summary, "First story")
        self.assertEqual(articles[0].link, "https://example.test/story")

    def test_missing_feed_title_uses_host_instead_of_article_title(self) -> None:
        data = b"""<rss><channel><item>
          <title>Story title</title><link>https://example.test/story</link>
        </item></channel></rss>"""

        articles = parse_feed(data, "https://example.test/rss")

        self.assertEqual(articles[0].source, "example.test")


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
        article = Article("Headline", "https://example.test/a", "Example", "", "")

        result = analyze_articles("climate", [article], "secret", "test-model")

        request = urlopen_mock.call_args.args[0]
        self.assertEqual(result, "Briefing")
        self.assertEqual(request.full_url, "https://api.openai.com/v1/chat/completions")
        self.assertIn(b"climate", request.data)


if __name__ == "__main__":
    unittest.main()
