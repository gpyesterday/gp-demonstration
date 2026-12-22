from dataclasses import dataclass


@dataclass(frozen=True)
class Article:
    title: str
    link: str
    source: str
    published: str
    summary: str
    categories: tuple[str, ...] = ()
