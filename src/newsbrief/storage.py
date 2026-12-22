import base64
import hashlib
import json
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urldefrag

from .models import Article


def load_articles(path: str | Path) -> list[Article]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid article JSON in {path}: {error}") from error

    if not isinstance(data, list):
        raise ValueError(f"Article file {path} must contain a JSON array.")

    articles = []
    required_fields = ("title", "link", "source", "published", "summary")
    for index, item in enumerate(data, start=1):
        if not isinstance(item, dict) or any(
            not isinstance(item.get(field), str) for field in required_fields
        ):
            raise ValueError(f"Article {index} in {path} has invalid or missing fields.")
        categories = item.get("categories", [])
        if not isinstance(categories, list) or any(
            not isinstance(category, str) for category in categories
        ):
            raise ValueError(f"Article {index} in {path} has invalid categories.")
        articles.append(
            Article(
                title=item["title"],
                link=item["link"],
                source=item["source"],
                published=item["published"],
                summary=item["summary"],
                categories=tuple(categories),
            )
        )
    return articles


def save_articles(path: str | Path, articles: list[Article]) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(
            [
                {
                    "title": article.title,
                    "link": article.link,
                    "source": article.source,
                    "published": article.published,
                    "summary": article.summary,
                    "categories": list(article.categories),
                }
                for article in articles
            ],
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def save_raw_feed(
    raw_dir: str | Path,
    *,
    feed_url: str,
    source_name: str,
    raw_data: bytes,
    collection_method: str,
) -> Path:
    collected_at = datetime.now(timezone.utc)
    timestamp = collected_at.strftime("%Y%m%dT%H%M%S.%fZ")
    source_id = hashlib.sha256(feed_url.encode("utf-8")).hexdigest()[:12]
    output = Path(raw_dir) / f"{timestamp}_{source_id}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(
            {
                "collected_at": collected_at.isoformat(),
                "source": {"name": source_name, "url": feed_url},
                "collection_method": collection_method,
                "raw_data_base64": base64.b64encode(raw_data).decode("ascii"),
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return output


def clean_articles(articles: list[Article]) -> list[Article]:
    cleaned = []
    seen: set[str] = set()
    for article in articles:
        key = urldefrag(article.link)[0].rstrip("/") or article.title.casefold()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(article)
    return cleaned


def filter_articles(
    articles: list[Article],
    category: str | None = None,
    date: str | None = None,
    limit: int | None = None,
) -> list[Article]:
    filtered = articles
    if category:
        wanted = category.casefold()
        filtered = [
            article
            for article in filtered
            if any(value.casefold() == wanted for value in article.categories)
        ]
    if date:
        filtered = [
            article for article in filtered if _published_on(article, date)
        ]
    return filtered[:limit] if limit is not None else filtered


def _published_on(article: Article, wanted_date: str) -> bool:
    value = article.published.strip()
    if not value:
        return False
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date() == date.fromisoformat(
            wanted_date
        )
    except ValueError:
        try:
            published = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return False
        return published is not None and published.date() == date.fromisoformat(wanted_date)
