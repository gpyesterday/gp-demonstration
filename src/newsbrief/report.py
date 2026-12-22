from collections import Counter
from datetime import datetime, timezone

from .models import Article


def render_report(topic: str, articles: list[Article], analysis: str) -> str:
    source_counts = Counter(article.source for article in articles)
    largest_count = max(source_counts.values(), default=0)
    lines = [
        f"# NewsBrief: {topic}",
        "",
        f"_Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}_",
        "",
        f"Collected **{len(articles)}** unique articles from "
        f"**{len(source_counts)}** sources.",
        "",
        "## Coverage by source",
        "",
    ]
    for source, count in sorted(source_counts.items()):
        bar_length = max(1, round(20 * count / largest_count))
        lines.append(f"- {source}: `{'#' * bar_length}` {count}")

    lines.extend(["", "## AI summary and analysis", "", analysis, "", "## Sources", ""])
    for index, article in enumerate(articles, start=1):
        date = f" ({article.published})" if article.published else ""
        lines.append(
            f"{index}. [{article.title}]({article.link}) — "
            f"{article.source}{date}"
        )
    return "\n".join(lines) + "\n"
