"""News specialist context gathering. Spec: APEXTR-INFRA-016."""
from typing import Any

from app.market.providers.alpaca_news import get_news


async def gather_context(symbol: str) -> dict[str, Any] | None:
    result = await get_news(symbol, limit=10)
    if not result.ok or not result.articles:
        # Zero articles is zero evidence — fail closed the same as a
        # degraded provider rather than letting the LLM generate over
        # nothing.
        return None

    return {
        "news_evidence_ids": [str(article["id"]) for article in result.articles],
        "news_articles": [
            {
                "headline": article.get("headline"),
                "summary": article.get("summary"),
                "source": article.get("source"),
                "created_at": article.get("created_at"),
            }
            for article in result.articles
        ],
    }
