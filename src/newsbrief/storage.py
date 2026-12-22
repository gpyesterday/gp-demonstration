import base64
import hashlib
import json
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from .models import Article, stable_article_id


def load_articles(path: str | Path) -> list[Article]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid article JSON in {path}: {error}") from error

    if not isinstance(data, list):
        raise ValueError(f"Article file {path} must contain a JSON array.")

    articles = []
    text_fields = ("title", "link", "source", "published", "summary", "id", "body")
    for index, item in enumerate(data, start=1):
        if not isinstance(item, dict) or any(
            item.get(field) is not None and not isinstance(item.get(field), str)
            for field in text_fields
        ):
            raise ValueError(f"Article {index} in {path} has invalid fields.")
        categories = item.get("categories") or []
        if not isinstance(categories, list) or any(
            not isinstance(category, str) for category in categories
        ):
            raise ValueError(f"Article {index} in {path} has invalid categories.")
        has_body = "body" in item
        articles.append(
            Article(
                title=item.get("title") or "",
                link=item.get("link") or "",
                source=item.get("source") or "",
                published=item.get("published") or "",
                summary=(item.get("summary") or "") if has_body else "",
                categories=tuple(categories),
                id=item.get("id") or stable_article_id(item.get("link") or ""),
                body=(item.get("body") or "") if has_body else item.get("summary") or "",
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
                    "id": article.id or stable_article_id(article.link),
                    "body": article.body,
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


def clean_articles(
    articles: list[Article], duplicate_policy: str = "skip"
) -> list[Article]:
    if duplicate_policy not in {"skip", "upsert"}:
        raise ValueError("Duplicate policy must be 'skip' or 'upsert'.")

    cleaned: list[Article] = []
    seen: dict[str, int] = {}
    for article in articles:
        title = _normalize_text(article.title)
        link = article.link.strip()
        published = _normalize_date(article.published)
        if not title or not published or not _is_valid_url(link):
            continue
        normalized = Article(
            title=title,
            link=link,
            source=_normalize_text(article.source),
            published=published,
            summary=_normalize_text(article.summary),
            categories=tuple(
                value
                for category in article.categories
                if (value := _normalize_text(category))
            ),
            id=article.id or stable_article_id(link),
            body=_normalize_text(article.body),
        )
        key = _duplicate_key(link)
        if key in seen:
            if duplicate_policy == "upsert":
                cleaned[seen[key]] = normalized
            continue
        seen[key] = len(cleaned)
        cleaned.append(normalized)
    return cleaned


def _normalize_text(value: str) -> str:
    return " ".join(value.split())


def _normalize_date(value: str) -> str:
    value = value.strip()
    if not value:
        return ""
    try:
        try:
            parsed_date = date.fromisoformat(value)
        except ValueError:
            parsed_datetime = datetime.fromisoformat(value.replace("Z", "+00:00"))
            parsed_date = parsed_datetime.date()
        return parsed_date.isoformat()
    except ValueError:
        try:
            parsed_datetime = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return ""
        return parsed_datetime.date().isoformat() if parsed_datetime else ""


def _is_valid_url(value: str) -> bool:
    if not value or any(character.isspace() for character in value):
        return False
    try:
        parsed = urlsplit(value)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            return False
        port = parsed.port
        return port is None or 0 <= port <= 65535
    except ValueError:
        return False


def _duplicate_key(value: str) -> str:
    parsed = urlsplit(value)
    path = parsed.path.rstrip("/")
    return urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), path, parsed.query, ""))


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
