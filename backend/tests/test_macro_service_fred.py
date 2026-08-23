import httpx
import pytest

from app.market.providers.fred import get_series_observations


def _fake_settings(**overrides):
    defaults = {"fred_api_key": "fred-key", "fred_base_url": "https://api.stlouisfed.org/fred"}
    defaults.update(overrides)
    return type("S", (), defaults)()


@pytest.mark.asyncio
async def test_degraded_when_api_key_missing(monkeypatch):
    monkeypatch.setattr("app.market.providers.fred.get_settings", lambda: _fake_settings(fred_api_key=None))

    result = await get_series_observations("DGS3MO")

    assert result.ok is False
    assert result.observations is None
    assert result.degraded_reason is not None


@pytest.mark.asyncio
async def test_returns_observations_on_success(monkeypatch):
    monkeypatch.setattr("app.market.providers.fred.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        assert url == "https://api.stlouisfed.org/fred/series/observations"
        assert kwargs["params"]["series_id"] == "DGS3MO"
        assert kwargs["params"]["api_key"] == "fred-key"
        assert kwargs["params"]["file_type"] == "json"
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={"observations": [{"date": "2026-08-20", "value": "5.25"}]},
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_series_observations("DGS3MO")

    assert result.ok is True
    assert result.observations[0]["value"] == "5.25"


@pytest.mark.asyncio
async def test_degraded_on_invalid_json_body(monkeypatch):
    monkeypatch.setattr("app.market.providers.fred.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        return httpx.Response(200, request=httpx.Request("GET", url), text="not json")

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_series_observations("DGS3MO")

    assert result.ok is False
    assert result.observations is None


@pytest.mark.asyncio
async def test_degraded_on_non_200(monkeypatch):
    monkeypatch.setattr("app.market.providers.fred.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        return httpx.Response(400, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_series_observations("BOGUS")

    assert result.ok is False
    assert result.observations is None


@pytest.mark.asyncio
async def test_degraded_on_network_error(monkeypatch):
    monkeypatch.setattr("app.market.providers.fred.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        raise httpx.ConnectTimeout("timed out")

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_series_observations("DGS3MO")

    assert result.ok is False
    assert result.degraded_reason is not None
