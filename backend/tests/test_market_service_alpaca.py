import httpx
import pytest

from app.market.providers.alpaca import get_asset, get_bars


def _fake_settings(**overrides):
    defaults = {
        "alpaca_api_key_id": "key-id",
        "alpaca_api_secret_key": "secret-key",
        "alpaca_trading_base_url": "https://paper-api.alpaca.markets",
        "alpaca_market_data_base_url": "https://data.alpaca.markets",
    }
    defaults.update(overrides)
    return type("S", (), defaults)()


@pytest.mark.asyncio
async def test_get_asset_degraded_when_credentials_missing(monkeypatch):
    monkeypatch.setattr(
        "app.market.providers.alpaca.get_settings",
        lambda: _fake_settings(alpaca_api_key_id=None, alpaca_api_secret_key=None),
    )

    result = await get_asset("AAPL")

    assert result.ok is False
    assert result.asset_class is None
    assert result.tradable is None
    assert result.degraded_reason is not None


@pytest.mark.asyncio
async def test_get_asset_returns_class_and_tradable_on_success(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpaca.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        assert url == "https://paper-api.alpaca.markets/v2/assets/AAPL"
        assert kwargs["headers"]["APCA-API-KEY-ID"] == "key-id"
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={"class": "us_equity", "tradable": True, "symbol": "AAPL"},
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_asset("AAPL")

    assert result.ok is True
    assert result.asset_class == "us_equity"
    assert result.tradable is True
    assert result.degraded_reason is None


@pytest.mark.asyncio
async def test_get_asset_degraded_on_non_200(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpaca.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        return httpx.Response(404, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_asset("NOTREAL")

    assert result.ok is False
    assert result.asset_class is None
    assert result.tradable is None


@pytest.mark.asyncio
async def test_get_asset_degraded_on_network_error(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpaca.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        raise httpx.ConnectTimeout("timed out")

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_asset("AAPL")

    assert result.ok is False
    assert result.degraded_reason is not None


@pytest.mark.asyncio
async def test_get_bars_degraded_when_credentials_missing(monkeypatch):
    monkeypatch.setattr(
        "app.market.providers.alpaca.get_settings",
        lambda: _fake_settings(alpaca_api_key_id=None, alpaca_api_secret_key=None),
    )

    result = await get_bars("AAPL")

    assert result.ok is False
    assert result.bars is None


@pytest.mark.asyncio
async def test_get_asset_degraded_on_invalid_json_body(monkeypatch):
    # E.g. a Cloudflare interstitial or proxy error page served with a 200.
    monkeypatch.setattr("app.market.providers.alpaca.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        return httpx.Response(200, request=httpx.Request("GET", url), text="<html>not json</html>")

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_asset("AAPL")

    assert result.ok is False
    assert result.asset_class is None
    assert result.tradable is None


@pytest.mark.asyncio
async def test_get_asset_degraded_when_body_is_json_but_not_an_object(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpaca.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        return httpx.Response(200, request=httpx.Request("GET", url), json=["unexpected", "array"])

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_asset("AAPL")

    assert result.ok is False


@pytest.mark.asyncio
async def test_get_bars_requests_a_historical_start_date(monkeypatch):
    """Regression for APEXTR-INFRA-028: without a `start` param, Alpaca's real
    bars endpoint returns only the current day's single bar regardless of
    `limit`, confirmed live. get_bars() must send a `start` date far enough
    back to actually cover the requested `limit` of trading days."""
    monkeypatch.setattr("app.market.providers.alpaca.get_settings", lambda: _fake_settings())

    captured_params = {}

    async def fake_get(self, url, **kwargs):
        captured_params.update(kwargs["params"])
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={"bars": [{"t": "2026-08-21T00:00:00Z", "o": 1, "h": 2, "l": 0.5, "c": 1.5, "v": 100}]},
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    await get_bars("AAPL", limit=25)

    assert "start" in captured_params
    assert captured_params["start"]


@pytest.mark.asyncio
async def test_get_bars_returns_bar_list_on_success(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpaca.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        assert url == "https://data.alpaca.markets/v2/stocks/AAPL/bars"
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={"bars": [{"t": "2026-08-21T00:00:00Z", "o": 1, "h": 2, "l": 0.5, "c": 1.5, "v": 100}]},
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_bars("AAPL")

    assert result.ok is True
    assert len(result.bars) == 1
    assert result.bars[0]["c"] == 1.5
