from html.parser import HTMLParser
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urldefrag, urlparse
from urllib.request import Request, urlopen
import re
import xml.etree.ElementTree as ET

from .models import Article
from .storage import save_raw_feed


DEFAULT_FEEDS = (
    "https://www.yna.co.kr/rss/news.xml",
    "https://www.yna.co.kr/rss/sports.xml",
)


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def _clean_html(value: str) -> str:
    parser = _TextExtractor()
    parser.feed(value)
    return re.sub(r"\s+", " ", " ".join(parser.parts)).strip()


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _child_text(element: ET.Element, *names: str) -> str:
    wanted = {name.lower() for name in names}
    for child in element:
        if _local_name(child.tag) in wanted:
            text = "".join(child.itertext()).strip()
            if text:
                return text
    return ""


def _feed_source(xml_data: bytes, feed_url: str) -> str:
    fallback = urlparse(feed_url).netloc or feed_url
    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError:
        return fallback
    channel = next(
        (node for node in root.iter() if _local_name(node.tag) == "channel"),
        root,
    )
    return _child_text(channel, "title") or fallback


def _article_link(element: ET.Element) -> str:
    for child in element:
        if _local_name(child.tag) == "link":
            href = child.attrib.get("href", "").strip()
            if href and child.attrib.get("rel", "alternate") == "alternate":
                return href
            if child.text and child.text.strip():
                return child.text.strip()
    return ""


def _categories(element: ET.Element) -> tuple[str, ...]:
    categories = []
    for child in element:
        if _local_name(child.tag) != "category":
            continue
        category = child.attrib.get("term", "").strip()
        if not category:
            category = "".join(child.itertext()).strip()
        if category and category not in categories:
            categories.append(category)
    return tuple(categories)


def parse_feed(xml_data: bytes, feed_url: str) -> list[Article]:
    """Parse RSS 2.0 or Atom XML into normalized articles."""
    root = ET.fromstring(xml_data)
    channel = next(
        (node for node in root.iter() if _local_name(node.tag) == "channel"),
        root,
    )
    source = _child_text(channel, "title") or urlparse(feed_url).netloc or feed_url
    entries = [
        node for node in root.iter()
        if _local_name(node.tag) in {"item", "entry"}
    ]

    articles = []
    for entry in entries:
        title = _child_text(entry, "title")
        link = _article_link(entry) or _child_text(entry, "link", "id", "guid")
        if not title or not link:
            continue
        body = (
            _child_text(entry, "encoded")
            or _child_text(entry, "content")
            or _child_text(entry, "description")
            or _child_text(entry, "summary")
        )
        articles.append(
            Article(
                title=_clean_html(title),
                link=link,
                source=source,
                published=_child_text(entry, "pubdate", "published", "updated", "date"),
                summary="",
                categories=_categories(entry),
                body=_clean_html(body),
            )
        )
    return articles


def fetch_feed(feed_url: str, timeout: float = 15) -> list[Article]:
    try:
        return parse_feed(_download_feed(feed_url, timeout), feed_url)
    except ET.ParseError as error:
        raise ValueError(f"Unable to read RSS feed {feed_url}: {error}") from error


def _download_feed(feed_url: str, timeout: float) -> bytes:
    try:
        request = Request(feed_url, headers={"User-Agent": "NewsBrief/0.1"})
        with urlopen(request, timeout=timeout) as response:
            return response.read()
    except (URLError, OSError, ValueError) as error:
        raise ValueError(f"Unable to read RSS feed {feed_url}: {error}") from error


def collect_articles(
    feed_urls: list[str],
    limit: int,
    timeout: float = 15,
    raw_dir: str | Path = "raw",
) -> tuple[list[Article], list[str]]:
    """Fetch and archive feeds, de-duplicate entries, and return per-feed errors."""
    articles: list[Article] = []
    failures: list[str] = []
    seen: set[str] = set()
    for feed_url in feed_urls:
        try:
            raw_data = _download_feed(feed_url, timeout)
        except ValueError as error:
            failures.append(str(error))
            continue
        save_raw_feed(
            raw_dir,
            feed_url=feed_url,
            source_name=_feed_source(raw_data, feed_url),
            raw_data=raw_data,
            collection_method="HTTP GET",
        )
        try:
            feed_articles = parse_feed(raw_data, feed_url)
        except ET.ParseError as error:
            failures.append(f"Unable to read RSS feed {feed_url}: {error}")
            continue
        for article in feed_articles:
            key = urldefrag(article.link)[0].rstrip("/") or article.title.casefold()
            if key not in seen:
                seen.add(key)
                articles.append(article)
    return articles[:limit], failures
