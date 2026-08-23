import httpx
import pytest

from app.market.providers.sec_edgar import get_company_facts


def _fake_settings(**overrides):
    defaults = {
        "sec_edgar_user_agent": "ApexTrade dev@example.com",
        "sec_edgar_base_url": "https://data.sec.gov",
    }
    defaults.update(overrides)
    return type("S", (), defaults)()


@pytest.mark.asyncio
async def test_degraded_when_user_agent_not_configured(monkeypatch):
    # SEC's fair-access policy requires a real contact User-Agent; we must
    # never send a fabricated one, so an unset config means Unavailable.
    monkeypatch.setattr(
        "app.market.providers.sec_edgar.get_settings", lambda: _fake_settings(sec_edgar_user_agent=None)
    )

    result = await get_company_facts("0000320193")

    assert result.ok is False
    assert result.facts is None
    assert "user-agent" in result.degraded_reason.lower() or "user agent" in result.degraded_reason.lower()


@pytest.mark.asyncio
async def test_returns_facts_on_success_and_zero_pads_cik(monkeypatch):
    monkeypatch.setattr("app.market.providers.sec_edgar.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        assert url == "https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json"
        assert kwargs["headers"]["User-Agent"] == "ApexTrade dev@example.com"
        return httpx.Response(200, request=httpx.Request("GET", url), json={"cik": 320193, "facts": {}})

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_company_facts("320193")

    assert result.ok is True
    assert result.facts["cik"] == 320193


@pytest.mark.asyncio
async def test_degraded_on_invalid_json_body(monkeypatch):
    monkeypatch.setattr("app.market.providers.sec_edgar.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        return httpx.Response(200, request=httpx.Request("GET", url), text="not json")

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_company_facts("320193")

    assert result.ok is False
    assert result.facts is None


@pytest.mark.asyncio
async def test_degraded_on_403_forbidden(monkeypatch):
    monkeypatch.setattr("app.market.providers.sec_edgar.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        return httpx.Response(403, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_company_facts("320193")

    assert result.ok is False
    assert result.facts is None


@pytest.mark.asyncio
async def test_degraded_on_network_error(monkeypatch):
    monkeypatch.setattr("app.market.providers.sec_edgar.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        raise httpx.ConnectTimeout("timed out")

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_company_facts("320193")

    assert result.ok is False
    assert result.degraded_reason is not None
