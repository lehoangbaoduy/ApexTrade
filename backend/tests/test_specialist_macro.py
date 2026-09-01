"""Macro specialist context gathering — FRED + Alpha Vantage earnings calendar.
Spec: APEXTR-INFRA-016."""
import pytest

from app.agents.specialists.macro import gather_context
from app.market.providers.alpha_vantage import EarningsCalendarResult
from app.market.providers.fred import SeriesObservationsResult


def _ok_series(value="3.1"):
    return SeriesObservationsResult(True, [{"date": "2026-08-01", "value": value}])


def _degraded_series():
    return SeriesObservationsResult(False, None, "FRED API key not configured")


@pytest.mark.asyncio
async def test_gather_context_returns_none_when_everything_is_degraded(monkeypatch):
    async def fake_series(series_id):
        return _degraded_series()

    async def fake_earnings(symbol=None, horizon="3month"):
        return EarningsCalendarResult(False, None, "Alpha Vantage API key not configured")

    monkeypatch.setattr("app.agents.specialists.macro.get_series_observations", fake_series)
    monkeypatch.setattr("app.agents.specialists.macro.get_earnings_calendar", fake_earnings)

    result = await gather_context("AAPL")

    assert result is None


@pytest.mark.asyncio
async def test_gather_context_returns_partial_data_when_only_some_series_succeed(monkeypatch):
    async def fake_series(series_id):
        if series_id == "CPIAUCSL":
            return _ok_series("3.1")
        return _degraded_series()

    async def fake_earnings(symbol=None, horizon="3month"):
        return EarningsCalendarResult(False, None, "throttled")

    monkeypatch.setattr("app.agents.specialists.macro.get_series_observations", fake_series)
    monkeypatch.setattr("app.agents.specialists.macro.get_earnings_calendar", fake_earnings)

    result = await gather_context("AAPL")

    assert result is not None
    assert "CPIAUCSL" in result["macro_series"]
    assert "FEDFUNDS" not in result["macro_series"]
    assert result["earnings_calendar_entry"] is None


@pytest.mark.asyncio
async def test_gather_context_includes_earnings_calendar_entry_when_present(monkeypatch):
    async def fake_series(series_id):
        return _degraded_series()

    async def fake_earnings(symbol=None, horizon="3month"):
        assert symbol == "AAPL"
        return EarningsCalendarResult(True, [{"symbol": "AAPL", "reportDate": "2026-09-15"}])

    monkeypatch.setattr("app.agents.specialists.macro.get_series_observations", fake_series)
    monkeypatch.setattr("app.agents.specialists.macro.get_earnings_calendar", fake_earnings)

    result = await gather_context("AAPL")

    assert result is not None
    assert result["earnings_calendar_entry"]["reportDate"] == "2026-09-15"


@pytest.mark.asyncio
async def test_gather_context_includes_all_four_series_when_all_succeed(monkeypatch):
    async def fake_series(series_id):
        return _ok_series()

    async def fake_earnings(symbol=None, horizon="3month"):
        return EarningsCalendarResult(True, [])

    monkeypatch.setattr("app.agents.specialists.macro.get_series_observations", fake_series)
    monkeypatch.setattr("app.agents.specialists.macro.get_earnings_calendar", fake_earnings)

    result = await gather_context("AAPL")

    assert set(result["macro_series"].keys()) == {"CPIAUCSL", "FEDFUNDS", "GDP", "UNRATE"}
