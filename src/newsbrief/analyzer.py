import json
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .models import Article


def analyze_articles(
    topic: str,
    articles: list[Article],
    api_key: str,
    model: str,
    base_url: str = "https://api.openai.com/v1",
    timeout: float = 60,
    task: str = "analysis",
) -> str:
    if not api_key:
        raise ValueError("OPENAI_API_KEY is not set.")
    if not model:
        raise ValueError("Set OPENAI_MODEL or provide --model.")

    article_data = [
        {
            "id": index,
            "title": article.title,
            "source": article.source,
            "published": article.published,
            "url": article.link,
            "body": article.body or article.summary,
        }
        for index, article in enumerate(articles, start=1)
    ]
    instruction = (
        "제공된 기사만 근거로 한국어 핵심 요약을 작성하세요. 주요 사실과 흐름을 "
        "간결하게 정리하고 각 항목의 근거를 [기사 번호]로 표시하세요. "
        "기사에 없는 사실은 추측하지 마세요."
        if task == "summary"
        else (
            "당신은 뉴스 분석가입니다. 제공된 기사만 근거로 한국어로 "
            "요약·분석하세요. 핵심 흐름, 주요 관점, 서로 다른 보도, "
            "유의할 불확실성을 정리하고 각 주장의 근거를 [기사 번호]로 "
            "표시하세요. 자료에 없는 사실은 추측하지 마세요."
        )
    )
    payload = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {
                "role": "system",
                "content": instruction,
            },
            {
                "role": "user",
                "content": (
                    f"관심 주제: {topic}\n"
                    "아래 JSON에 포함된 뉴스로 간결한 브리핑을 작성하세요.\n"
                    f"{json.dumps(article_data, ensure_ascii=False)}"
                ),
            },
        ],
    }
    request = Request(
        f"{base_url.rstrip('/')}/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise ValueError(
            f"AI API returned HTTP {error.code}: {detail or error.reason}"
        ) from error
    except (URLError, OSError, HTTPException, json.JSONDecodeError) as error:
        raise ValueError(f"Unable to get AI analysis: {error}") from error

    try:
        content = result["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise ValueError("AI API response did not contain a chat completion.") from error
    if not isinstance(content, str) or not content.strip():
        raise ValueError("AI API returned an empty analysis.")
    return content.strip()
