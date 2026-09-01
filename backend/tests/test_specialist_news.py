"""News specialist context gathering. Spec: APEXTR-INFRA-016."""
import pytest

from app.agents.specialists.news import gather_context
from app.market.providers.alpaca_news import NewsResult


@pytest.mark.asyncio
async def test_gather_context_returns_none_when_news_is_degraded(monkeypatch):
    async def fake_get_news(symbol, limit=10):
        return NewsResult(False, None, "Alpaca API credentials not configured")

    monkeypatch.setattr("app.agents.specialists.news.get_news", fake_get_news)

    result = await gather_context("AAPL")

    assert result is None


@pytest.mark.asyncio
async def test_gather_context_returns_evidence_ids_and_articles_on_success(monkeypatch):
    articles = [
        {"id": 101, "headline": "Apple announces buyback", "summary": "...", "source": "Reuters",
         "created_at": "2026-08-24T12:00:00Z"},
        {"id": 102, "headline": "Apple supplier warns", "summary": "...", "source": "Bloomberg",
         "created_at": "2026-08-23T09:00:00Z"},
    ]

    async def fake_get_news(symbol, limit=10):
        assert symbol == "AAPL"
        return NewsResult(True, articles)

    monkeypatch.setattr("app.agents.specialists.news.get_news", fake_get_news)

    result = await gather_context("AAPL")

    assert result is not None
    assert result["news_evidence_ids"] == ["101", "102"]
    assert len(result["news_articles"]) == 2
    assert result["news_articles"][0]["headline"] == "Apple announces buyback"


@pytest.mark.asyncio
async def test_gather_context_returns_none_when_no_articles_are_available(monkeypatch):
    # Zero evidence must fail closed the same as a degraded provider —
    # otherwise the LLM gets called with nothing to reason over.
    async def fake_get_news(symbol, limit=10):
        return NewsResult(True, [])

    monkeypatch.setattr("app.agents.specialists.news.get_news", fake_get_news)

    result = await gather_context("AAPL")

    assert result is None
