"""Alpaca options-chain + market-calendar provider functions. Spec: APEXTR-INFRA-047.

Confirmed live this session (real keys, read-only GETs): `/v2/options/contracts`
(trading API) returns real contracts; `/v1beta1/options/snapshots/{symbol}`
(market data API) returns real bid/ask quotes but no Greeks/IV; `/v2/clock`
and `/v2/calendar` (trading API) return real NYSE open/close/holiday data.
Mirrors the existing get_asset/get_bars pattern in this same module exactly.
"""
import httpx
import pytest

from app.market.providers.alpaca import (
    get_market_calendar,
    get_market_clock,
    get_option_contracts,
    get_option_snapshots,
)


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
async def test_get_option_contracts_degraded_when_credentials_missing(monkeypatch):
    monkeypatch.setattr(
        "app.market.providers.alpaca.get_settings",
        lambda: _fake_settings(alpaca_api_key_id=None, alpaca_api_secret_key=None),
    )

    result = await get_option_contracts("AAPL")

    assert result.ok is False
    assert result.contracts is None
    assert result.degraded_reason is not None


@pytest.mark.asyncio
async def test_get_option_contracts_returns_contracts_on_success(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpaca.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        assert url == "https://paper-api.alpaca.markets/v2/options/contracts"
        assert kwargs["params"]["underlying_symbols"] == "AAPL"
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={"option_contracts": [
                {"symbol": "AAPL260918C00190000", "strike_price": "190", "expiration_date": "2026-09-18", "type": "call"},
            ]},
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_option_contracts("AAPL")

    assert result.ok is True
    assert len(result.contracts) == 1
    assert result.contracts[0]["symbol"] == "AAPL260918C00190000"


@pytest.mark.asyncio
async def test_get_option_contracts_degraded_on_non_200(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpaca.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        return httpx.Response(404, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_option_contracts("NOTREAL")

    assert result.ok is False
    assert result.contracts is None


@pytest.mark.asyncio
async def test_get_option_snapshots_degraded_when_credentials_missing(monkeypatch):
    monkeypatch.setattr(
        "app.market.providers.alpaca.get_settings",
        lambda: _fake_settings(alpaca_api_key_id=None, alpaca_api_secret_key=None),
    )

    result = await get_option_snapshots("AAPL")

    assert result.ok is False
    assert result.snapshots is None


@pytest.mark.asyncio
async def test_get_option_snapshots_returns_quotes_on_success(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpaca.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        assert url == "https://data.alpaca.markets/v1beta1/options/snapshots/AAPL"
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={"snapshots": {
                "AAPL260918C00190000": {"latestQuote": {"ap": 5.10, "bp": 4.90}},
            }},
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_option_snapshots("AAPL")

    assert result.ok is True
    assert "AAPL260918C00190000" in result.snapshots
    assert result.snapshots["AAPL260918C00190000"]["latestQuote"]["ap"] == 5.10


@pytest.mark.asyncio
async def test_get_market_clock_returns_open_state_on_success(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpaca.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        assert url == "https://paper-api.alpaca.markets/v2/clock"
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={"is_open": True, "next_open": "2026-08-28T09:30:00-04:00", "next_close": "2026-08-27T16:00:00-04:00"},
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_market_clock()

    assert result.ok is True
    assert result.is_open is True


@pytest.mark.asyncio
async def test_get_market_clock_degraded_when_credentials_missing(monkeypatch):
    monkeypatch.setattr(
        "app.market.providers.alpaca.get_settings",
        lambda: _fake_settings(alpaca_api_key_id=None, alpaca_api_secret_key=None),
    )

    result = await get_market_clock()

    assert result.ok is False
    assert result.is_open is None


@pytest.mark.asyncio
async def test_get_market_calendar_returns_days_on_success(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpaca.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        assert url == "https://paper-api.alpaca.markets/v2/calendar"
        assert kwargs["params"] == {"start": "2026-08-27", "end": "2026-09-10"}
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json=[{"date": "2026-08-27", "open": "09:30", "close": "16:00"}],
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_market_calendar("2026-08-27", "2026-09-10")

    assert result.ok is True
    assert len(result.days) == 1
    assert result.days[0]["date"] == "2026-08-27"


@pytest.mark.asyncio
async def test_get_market_calendar_degraded_when_credentials_missing(monkeypatch):
    monkeypatch.setattr(
        "app.market.providers.alpaca.get_settings",
        lambda: _fake_settings(alpaca_api_key_id=None, alpaca_api_secret_key=None),
    )

    result = await get_market_calendar("2026-08-27", "2026-09-10")

    assert result.ok is False
    assert result.days is None


@pytest.mark.asyncio
async def test_get_market_calendar_degraded_when_body_is_not_a_json_array(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpaca.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        return httpx.Response(200, request=httpx.Request("GET", url), json={"unexpected": "object"})

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_market_calendar("2026-08-27", "2026-09-10")

    assert result.ok is False
    assert result.days is None
