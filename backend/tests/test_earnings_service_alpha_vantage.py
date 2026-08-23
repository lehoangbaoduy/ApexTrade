import httpx
import pytest

from app.market.providers.alpha_vantage import get_earnings_calendar


def _fake_settings(**overrides):
    defaults = {"alpha_vantage_api_key": "av-key", "alpha_vantage_base_url": "https://www.alphavantage.co"}
    defaults.update(overrides)
    return type("S", (), defaults)()


@pytest.mark.asyncio
async def test_degraded_when_api_key_missing(monkeypatch):
    monkeypatch.setattr(
        "app.market.providers.alpha_vantage.get_settings", lambda: _fake_settings(alpha_vantage_api_key=None)
    )

    result = await get_earnings_calendar(symbol="AAPL")

    assert result.ok is False
    assert result.entries is None
    assert result.degraded_reason is not None


@pytest.mark.asyncio
async def test_parses_csv_response_into_entries(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpha_vantage.get_settings", lambda: _fake_settings())

    csv_body = "symbol,name,reportDate,fiscalDateEnding,estimate,currency\nAAPL,Apple Inc,2026-10-29,2026-09-30,1.5,USD\n"

    async def fake_get(self, url, **kwargs):
        assert url == "https://www.alphavantage.co/query"
        assert kwargs["params"]["function"] == "EARNINGS_CALENDAR"
        assert kwargs["params"]["apikey"] == "av-key"
        return httpx.Response(200, request=httpx.Request("GET", url), text=csv_body)

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_earnings_calendar(symbol="AAPL")

    assert result.ok is True
    assert len(result.entries) == 1
    assert result.entries[0]["symbol"] == "AAPL"


@pytest.mark.asyncio
async def test_degraded_not_fabricated_success_on_plain_text_throttle_message(monkeypatch):
    # NFR-0001 regression: a plain-text throttle notice (no leading "{", so
    # the JSON-body check misses it) must not be silently accepted as valid
    # empty CSV — csv.DictReader would happily treat the whole line as a
    # single bogus header with zero data rows, which looks identical to "no
    # earnings scheduled" unless we validate the CSV shape itself.
    monkeypatch.setattr("app.market.providers.alpha_vantage.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            text="Thank you for using Alpha Vantage! Our standard API rate limit is 25 requests per day.",
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_earnings_calendar(symbol="AAPL")

    assert result.ok is False
    assert result.entries is None


@pytest.mark.asyncio
async def test_degraded_when_rate_limited_json_note_returned_with_200(monkeypatch):
    # Alpha Vantage can return HTTP 200 with a JSON {"Note": ...} body instead
    # of the expected CSV when the key is rate-limited — this must not be
    # parsed as if it were real earnings data.
    monkeypatch.setattr("app.market.providers.alpha_vantage.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={"Note": "Thank you for using Alpha Vantage! Our standard API rate limit is..."},
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_earnings_calendar(symbol="AAPL")

    assert result.ok is False
    assert result.entries is None
    assert result.degraded_reason is not None


@pytest.mark.asyncio
async def test_legitimately_empty_calendar_is_still_ok_true(monkeypatch):
    # A correctly-shaped CSV header with zero data rows is a real, valid
    # answer ("no earnings scheduled in this horizon") and must not be
    # confused with the malformed-response case above.
    monkeypatch.setattr("app.market.providers.alpha_vantage.get_settings", lambda: _fake_settings())

    csv_body = "symbol,name,reportDate,fiscalDateEnding,estimate,currency\n"

    async def fake_get(self, url, **kwargs):
        return httpx.Response(200, request=httpx.Request("GET", url), text=csv_body)

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_earnings_calendar(symbol="ZZZZ")

    assert result.ok is True
    assert result.entries == []


@pytest.mark.asyncio
async def test_degraded_on_non_200(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpha_vantage.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        return httpx.Response(500, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_earnings_calendar(symbol="AAPL")

    assert result.ok is False


@pytest.mark.asyncio
async def test_degraded_on_network_error(monkeypatch):
    monkeypatch.setattr("app.market.providers.alpha_vantage.get_settings", lambda: _fake_settings())

    async def fake_get(self, url, **kwargs):
        raise httpx.ConnectTimeout("timed out")

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    result = await get_earnings_calendar(symbol="AAPL")

    assert result.ok is False
    assert result.degraded_reason is not None
