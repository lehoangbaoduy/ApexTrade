"""Tradier sandbox options provider adapter. Spec: APEXTR-INFRA-017.

flow stays PAUSED in specialists/registry.py — this adapter is built and
tested but not yet wired into any active specialist dispatch.
"""
import httpx
import pytest

from app.market.providers.tradier import get_options_chain


def _fake_settings(**overrides):
    defaults = {
        "tradier_api_key": "sandbox-token",
        "tradier_base_url": "https://sandbox.tradier.com/v1",
    }
    defaults.update(overrides)
    return type("S", (), defaults)()


def _expirations_response(url, dates):
    return httpx.Response(200, request=httpx.Request("GET", url), json={"expirations": {"date": dates}})


def _chain_response(url, options):
    return httpx.Response(200, request=httpx.Request("GET", url), json={"options": {"option": options}})


@pytest.mark.asyncio
async def test_get_options_chain_degraded_when_credentials_missing(monkeypatch):
    monkeypatch.setattr(
        "app.market.providers.tradier.get_settings",
        lambda: _fake_settings(tradier_api_key=None),
    )

    result = await get_options_chain("AAPL")

    assert result.ok is False
    assert result.contracts is None
    assert result.degraded_reason == "Tradier API credentials not configured"


@pytest.mark.asyncio
async def test_get_options_chain_sends_expected_requests(monkeypatch):
    monkeypatch.setattr("app.market.providers.tradier.get_settings", lambda: _fake_settings())
    calls = []

    async def fake_get(self, url, **kwargs):
        calls.append(url)
        if url.endswith("/markets/options/expirations"):
            assert kwargs["headers"]["Authorization"] == "Bearer sandbox-token"
            assert kwargs["params"] == {"symbol": "AAPL"}
            return _expirations_response(url, ["2026-09-18"])
        assert url.endswith("/markets/options/chains")
        assert kwargs["params"] == {"symbol": "AAPL", "expiration": "2026-09-18", "greeks": "true"}
        return _chain_response(url, [])

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_options_chain("AAPL")

    assert result.ok is True
    assert result.contracts == []
    assert len(calls) == 2


@pytest.mark.asyncio
async def test_get_options_chain_picks_nearest_expiration(monkeypatch):
    monkeypatch.setattr("app.market.providers.tradier.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        if url.endswith("/markets/options/expirations"):
            return _expirations_response(url, ["2026-10-16", "2026-09-18", "2026-11-20"])
        assert kwargs["params"]["expiration"] == "2026-09-18"
        return _chain_response(url, [])

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_options_chain("AAPL")

    assert result.ok is True


@pytest.mark.asyncio
async def test_get_options_chain_handles_single_expiration_collapsed_to_string(monkeypatch):
    # Tradier's XML->JSON translation collapses a single-item collection to a
    # bare value instead of a one-item list — documented API behavior.
    monkeypatch.setattr("app.market.providers.tradier.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        if url.endswith("/markets/options/expirations"):
            return _expirations_response(url, "2026-09-18")
        assert kwargs["params"]["expiration"] == "2026-09-18"
        return _chain_response(url, [])

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_options_chain("AAPL")

    assert result.ok is True


@pytest.mark.asyncio
async def test_get_options_chain_handles_single_contract_collapsed_to_object(monkeypatch):
    monkeypatch.setattr("app.market.providers.tradier.get_settings", lambda: _fake_settings())
    single_contract = {"symbol": "AAPL260918C00200000", "option_type": "call", "volume": 5, "open_interest": 10}

    async def fake_get(self, url, **kwargs):
        if url.endswith("/markets/options/expirations"):
            return _expirations_response(url, ["2026-09-18"])
        return _chain_response(url, single_contract)

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_options_chain("AAPL")

    assert result.ok is True
    assert result.contracts == [single_contract]


@pytest.mark.asyncio
async def test_get_options_chain_degraded_when_no_expirations_available(monkeypatch):
    monkeypatch.setattr("app.market.providers.tradier.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        return _expirations_response(url, None)

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_options_chain("AAPL")

    assert result.ok is False
    assert result.contracts is None
    assert result.degraded_reason is not None


@pytest.mark.asyncio
async def test_get_options_chain_degraded_on_non_200_expirations(monkeypatch):
    monkeypatch.setattr("app.market.providers.tradier.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        return httpx.Response(500, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_options_chain("AAPL")

    assert result.ok is False
    assert result.contracts is None
    assert "500" in result.degraded_reason


@pytest.mark.asyncio
async def test_get_options_chain_degraded_on_non_200_chain(monkeypatch):
    monkeypatch.setattr("app.market.providers.tradier.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        if url.endswith("/markets/options/expirations"):
            return _expirations_response(url, ["2026-09-18"])
        return httpx.Response(503, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_options_chain("AAPL")

    assert result.ok is False
    assert "503" in result.degraded_reason


@pytest.mark.asyncio
async def test_get_options_chain_degraded_on_network_error(monkeypatch):
    monkeypatch.setattr("app.market.providers.tradier.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        raise httpx.ConnectTimeout("timed out")

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_options_chain("AAPL")

    assert result.ok is False
    assert result.degraded_reason is not None


@pytest.mark.asyncio
async def test_get_options_chain_degraded_on_invalid_json_body(monkeypatch):
    monkeypatch.setattr("app.market.providers.tradier.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        if url.endswith("/markets/options/expirations"):
            return _expirations_response(url, ["2026-09-18"])
        return httpx.Response(200, request=httpx.Request("GET", url), text="<html>not json</html>")

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_options_chain("AAPL")

    assert result.ok is False
    assert result.degraded_reason is not None


@pytest.mark.asyncio
async def test_get_options_chain_degraded_on_invalid_json_expirations(monkeypatch):
    # The expirations call itself returns a non-JSON body — distinct from
    # the chain-call invalid-JSON case above, which never exercises this
    # earlier parse_error branch.
    monkeypatch.setattr("app.market.providers.tradier.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        return httpx.Response(200, request=httpx.Request("GET", url), text="<html>not json</html>")

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_options_chain("AAPL")

    assert result.ok is False
    assert "expirations" in result.degraded_reason


@pytest.mark.asyncio
async def test_get_options_chain_degraded_on_network_error_in_chain_request(monkeypatch):
    # Expirations succeeds; the second (chain) request is what fails here —
    # distinct from the all-calls-fail case above, which never exercises
    # get_options_chain's own try/except around the chain request.
    monkeypatch.setattr("app.market.providers.tradier.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        if url.endswith("/markets/options/expirations"):
            return _expirations_response(url, ["2026-09-18"])
        raise httpx.ConnectError("chain request failed")

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_options_chain("AAPL")

    assert result.ok is False
    assert "chain" in result.degraded_reason.lower()
