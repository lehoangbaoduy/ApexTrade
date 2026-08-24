import pytest

from app.market.providers.alpaca import AssetLookupResult
from app.market.service import resolve_and_check_symbol


@pytest.mark.asyncio
async def test_resolve_and_check_symbol_eligible_equity(monkeypatch):
    async def fake_get_asset(symbol):
        assert symbol == "AAPL"
        return AssetLookupResult(True, "us_equity", True)

    monkeypatch.setattr("app.market.service.get_asset", fake_get_asset)

    result = await resolve_and_check_symbol("AAPL")

    assert result.eligible is True
    assert result.source == "alpaca"
    assert result.asset_class == "us_equity"
    assert result.tradable is True


@pytest.mark.asyncio
async def test_resolve_and_check_symbol_rejects_volatility_index(monkeypatch):
    async def fake_get_asset(symbol):
        return AssetLookupResult(True, "us_equity", True)

    monkeypatch.setattr("app.market.service.get_asset", fake_get_asset)

    result = await resolve_and_check_symbol("VXX")

    assert result.eligible is False
    assert "volatility" in result.reason.lower()
    assert result.source == "alpaca"


@pytest.mark.asyncio
async def test_resolve_and_check_symbol_rejects_crypto_asset_class(monkeypatch):
    async def fake_get_asset(symbol):
        return AssetLookupResult(True, "crypto", True)

    monkeypatch.setattr("app.market.service.get_asset", fake_get_asset)

    result = await resolve_and_check_symbol("BTCUSD")

    assert result.eligible is False
    assert result.source == "alpaca"


@pytest.mark.asyncio
async def test_resolve_and_check_symbol_honest_unavailable_when_provider_down_generic_reason(monkeypatch):
    # Regression (security review): the underlying provider's degraded_reason
    # can contain leaked implementation detail (e.g. an httpx exception class
    # name like "ConnectTimeout"). resolve_and_check_symbol must not pass
    # that raw string through to API callers — only a stable, generic reason.
    async def fake_get_asset(symbol):
        return AssetLookupResult(False, None, None, "Alpaca asset lookup request failed: ConnectTimeout")

    monkeypatch.setattr("app.market.service.get_asset", fake_get_asset)

    result = await resolve_and_check_symbol("AAPL")

    assert result.eligible is False
    assert result.source == "unavailable"
    assert result.asset_class is None
    assert result.tradable is None
    assert result.reason == "asset lookup provider unavailable"
    assert "ConnectTimeout" not in result.reason
