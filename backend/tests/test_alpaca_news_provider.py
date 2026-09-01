"""Alpaca News provider adapter. Spec: APEXTR-INFRA-015."""
import httpx
import pytest

from app.market.providers.alpaca_news import get_news


def _fake_settings(**overrides):
    defaults = {
        "alpaca_api_key_id": "key-id",
        "alpaca_api_secret_key": "secret-key",
        "alpaca_market_data_base_url": "https://data.alpaca.markets",
    }
    defaults.update(overrides)
    return type("S", (), defaults)()


@pytest.mark.asyncio
async def test_get_news_degraded_when_credentials_missing(monkeypatch):
    monkeypatch.setattr(
        "app.market.providers.alpaca_news.get_settings",
        lambda: _fake_settings(alpaca_api_key_id=None, alpaca_api_secret_key=None),
    )

    result = await get_news("AAPL")

    assert result.ok is False
    assert result.articles is None
    assert result.degraded_reason == "Alpaca API credentials not configured"


@pytest.mark.asyncio
async def test_get_news_sends_expected_request(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpaca_news.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        assert url == "https://data.alpaca.markets/v1beta1/news"
        assert kwargs["headers"]["APCA-API-KEY-ID"] == "key-id"
        assert kwargs["params"] == {
            "symbols": "AAPL", "limit": 10, "sort": "desc", "exclude_contentless": "true",
        }
        return httpx.Response(200, request=httpx.Request("GET", url), json={"news": [], "next_page_token": None})

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_news("AAPL")

    assert result.ok is True
    assert result.articles == []


@pytest.mark.asyncio
async def test_get_news_respects_limit_param(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpaca_news.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        assert kwargs["params"]["limit"] == 5
        return httpx.Response(200, request=httpx.Request("GET", url), json={"news": []})

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    await get_news("AAPL", limit=5)


@pytest.mark.asyncio
async def test_get_news_sorts_articles_by_created_at_descending(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpaca_news.get_settings", lambda: _fake_settings())

    # Upstream hands these back out of order (oldest first) — the adapter
    # must sort itself rather than trusting the sort=desc request param.
    articles = [
        {"id": 1, "headline": "oldest", "created_at": "2026-08-20T00:00:00Z"},
        {"id": 2, "headline": "newest", "created_at": "2026-08-22T00:00:00Z"},
        {"id": 3, "headline": "middle", "created_at": "2026-08-21T00:00:00Z"},
    ]

    async def fake_get(self, url, **kwargs):
        return httpx.Response(200, request=httpx.Request("GET", url), json={"news": articles})

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_news("AAPL")

    assert [a["headline"] for a in result.articles] == ["newest", "middle", "oldest"]


@pytest.mark.asyncio
async def test_get_news_degraded_on_non_200(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpaca_news.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        return httpx.Response(500, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_news("AAPL")

    assert result.ok is False
    assert result.articles is None
    assert "500" in result.degraded_reason


@pytest.mark.asyncio
async def test_get_news_degraded_on_network_error(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpaca_news.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        raise httpx.ConnectTimeout("timed out")

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_news("AAPL")

    assert result.ok is False
    assert result.degraded_reason is not None


@pytest.mark.asyncio
async def test_get_news_degraded_on_invalid_json_body(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpaca_news.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        return httpx.Response(200, request=httpx.Request("GET", url), text="<html>not json</html>")

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_news("AAPL")

    assert result.ok is False
    assert result.articles is None
    assert result.degraded_reason is not None


@pytest.mark.asyncio
async def test_get_news_degraded_when_an_article_is_missing_created_at(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpaca_news.get_settings", lambda: _fake_settings())

    articles = [
        {"id": 1, "headline": "has field", "created_at": "2026-08-22T00:00:00Z"},
        {"id": 2, "headline": "no field"},
    ]

    async def fake_get(self, url, **kwargs):
        return httpx.Response(200, request=httpx.Request("GET", url), json={"news": articles})

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_news("AAPL")

    assert result.ok is False
    assert result.articles is None
    assert result.degraded_reason is not None
