"""Event Risk specialist context gathering — real Alpha Vantage earnings
calendar read as catalyst-proximity risk. Spec: APEXTR-INFRA-038."""
from datetime import UTC, datetime, timedelta

import pytest

from app.agents.specialists.event_risk import gather_context
from app.market.providers.alpha_vantage import EarningsCalendarResult


@pytest.mark.asyncio
async def test_gather_context_returns_none_when_earnings_calendar_is_degraded(monkeypatch):
    async def fake_earnings(symbol=None, horizon="3month"):
        return EarningsCalendarResult(False, None, "Alpha Vantage API key not configured")

    monkeypatch.setattr("app.agents.specialists.event_risk.get_earnings_calendar", fake_earnings)

    result = await gather_context("AAPL")

    assert result is None


@pytest.mark.asyncio
async def test_gather_context_returns_none_when_no_entries(monkeypatch):
    async def fake_earnings(symbol=None, horizon="3month"):
        return EarningsCalendarResult(True, [])

    monkeypatch.setattr("app.agents.specialists.event_risk.get_earnings_calendar", fake_earnings)

    result = await gather_context("AAPL")

    assert result is None


@pytest.mark.asyncio
async def test_gather_context_returns_none_when_report_date_is_unparseable(monkeypatch):
    async def fake_earnings(symbol=None, horizon="3month"):
        return EarningsCalendarResult(True, [{"symbol": "AAPL", "reportDate": "not-a-date"}])

    monkeypatch.setattr("app.agents.specialists.event_risk.get_earnings_calendar", fake_earnings)

    result = await gather_context("AAPL")

    assert result is None


@pytest.mark.asyncio
async def test_gather_context_returns_none_when_report_date_is_in_the_past(monkeypatch):
    # A calendar entry whose reportDate has already passed is not a
    # forward-looking catalyst — treating it as one would fabricate
    # "imminent" risk from a stale event (NFR-0001). Flagged HIGH by code
    # review.
    past_date = (datetime.now(UTC) - timedelta(days=2)).date()

    async def fake_earnings(symbol=None, horizon="3month"):
        return EarningsCalendarResult(True, [{"symbol": "AAPL", "reportDate": past_date.isoformat()}])

    monkeypatch.setattr("app.agents.specialists.event_risk.get_earnings_calendar", fake_earnings)

    result = await gather_context("AAPL")

    assert result is None


@pytest.mark.asyncio
async def test_gather_context_computes_real_days_until_earnings(monkeypatch):
    report_date = (datetime.now(UTC) + timedelta(days=5)).date()

    async def fake_earnings(symbol=None, horizon="3month"):
        return EarningsCalendarResult(True, [{"symbol": "AAPL", "reportDate": report_date.isoformat()}])

    monkeypatch.setattr("app.agents.specialists.event_risk.get_earnings_calendar", fake_earnings)

    result = await gather_context("AAPL")

    assert result is not None
    assert result["days_until_earnings"] == 5
    assert result["next_earnings_date"] == report_date.isoformat()
    assert result["event_evidence_ids"] == ["alpha_vantage:earnings_calendar"]
