from dataclasses import dataclass
import hashlib


def stable_article_id(link: str) -> str:
    return hashlib.sha256(link.encode("utf-8")).hexdigest()[:12]


@dataclass(frozen=True)
class Article:
    title: str
    link: str
    source: str
    published: str
    summary: str
    categories: tuple[str, ...] = ()
    id: str = ""
    body: str = ""
