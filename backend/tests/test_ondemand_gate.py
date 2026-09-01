"""On-demand Committee request gating — PRD §15.3/§15.5/§15.7. Spec: APEXTR-INFRA-025.

Rate limit and budget checks are pure DB queries against tables this phase
already owns (pipeline_runs, llm_spend/organization_config). Data freshness
deliberately does NOT gate on the ProviderHealth table: record_probe_result
(app/market/service.py) has no production callers anywhere in this
codebase, so every ProviderHealth row would forever read as "never probed"
— gating on it would reject every on-demand request unconditionally. A
live get_bars(symbol) call is the only honest signal available this phase,
mirroring the existing check_symbol_for_material_move pattern in
scheduler/monitor.py.
"""
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.auth.models import User
from app.cost.models import LlmSpend
from app.market.providers.alpaca import BarsResult
from app.pipeline.ondemand_gate import (
    ON_DEMAND_RATE_LIMIT_PER_HOUR,
    check_budget,
    check_data_freshness,
    check_on_demand_gates,
    check_rate_limit,
)
from app.pipeline.service import create_run


async def _make_user(session, email="ondemand-gate-user@example.com"):
    user = User(id=uuid.uuid4(), email=email, password_hash="x", created_at=datetime.now(UTC))
    session.add(user)
    await session.commit()
    return user


def _bars_ok():
    return BarsResult(True, [{"t": "2026-08-25T00:00:00Z", "o": 100, "h": 101, "l": 99, "c": 100, "v": 1}])


# --- check_rate_limit ---------------------------------------------------

@pytest.mark.asyncio
async def test_check_rate_limit_ok_when_under_the_hourly_cap(db_session):
    user = await _make_user(db_session)
    for _ in range(ON_DEMAND_RATE_LIMIT_PER_HOUR - 1):
        await create_run(db_session, symbol="AAPL", source="manual", user_id=user.id)

    result = await check_rate_limit(db_session, user.id)

    assert result.ok is True


@pytest.mark.asyncio
async def test_check_rate_limit_rejects_at_the_hourly_cap(db_session):
    user = await _make_user(db_session)
    for _ in range(ON_DEMAND_RATE_LIMIT_PER_HOUR):
        await create_run(db_session, symbol="AAPL", source="manual", user_id=user.id)

    result = await check_rate_limit(db_session, user.id)

    assert result.ok is False
    assert "rate limit" in result.reason.lower()


@pytest.mark.asyncio
async def test_check_rate_limit_ignores_requests_outside_the_window(db_session):
    user = await _make_user(db_session)
    for _ in range(ON_DEMAND_RATE_LIMIT_PER_HOUR):
        run = await create_run(db_session, symbol="AAPL", source="manual", user_id=user.id)
        await db_session.execute(
            text("UPDATE pipeline_runs SET created_at = :ts WHERE id = :id"),
            {"ts": datetime.now(UTC) - timedelta(hours=2), "id": run.id},
        )
    await db_session.commit()

    result = await check_rate_limit(db_session, user.id)

    assert result.ok is True


@pytest.mark.asyncio
async def test_check_rate_limit_ignores_other_users_requests(db_session):
    user = await _make_user(db_session)
    other_user = await _make_user(db_session, email="other@example.com")
    for _ in range(ON_DEMAND_RATE_LIMIT_PER_HOUR):
        await create_run(db_session, symbol="AAPL", source="manual", user_id=other_user.id)

    result = await check_rate_limit(db_session, user.id)

    assert result.ok is True


@pytest.mark.asyncio
async def test_check_rate_limit_ignores_scheduler_sourced_runs(db_session):
    user = await _make_user(db_session)
    for _ in range(ON_DEMAND_RATE_LIMIT_PER_HOUR):
        await create_run(db_session, symbol="AAPL", source="event")

    result = await check_rate_limit(db_session, user.id)

    assert result.ok is True


# --- check_budget ---------------------------------------------------------

@pytest.mark.asyncio
async def test_check_budget_ok_when_under_the_cap(db_session):
    result = await check_budget(db_session)
    assert result.ok is True


@pytest.mark.asyncio
async def test_check_budget_rejects_when_the_monthly_cap_is_exhausted(db_session):
    now = datetime.now(UTC)
    db_session.add(LlmSpend(
        id=uuid.uuid4(), purpose="director_synthesis", model="claude-sonnet-5", status="completed",
        estimated_cost_usd=Decimal("10.00"), actual_cost_usd=Decimal("10.00"),
        tokens_in=1000, tokens_out=1000, created_at=now, updated_at=now,
    ))
    await db_session.commit()

    result = await check_budget(db_session)

    assert result.ok is False
    assert "budget" in result.reason.lower()


# --- check_data_freshness --------------------------------------------------

@pytest.mark.asyncio
async def test_check_data_freshness_ok_when_bars_call_succeeds(monkeypatch):
    async def fake_get_bars(symbol, timeframe="1Day", limit=1):
        return _bars_ok()

    monkeypatch.setattr("app.pipeline.ondemand_gate.get_bars", fake_get_bars)

    result = await check_data_freshness("AAPL")

    assert result.ok is True


@pytest.mark.asyncio
async def test_check_data_freshness_rejects_when_bars_call_is_degraded(monkeypatch):
    async def fake_get_bars(symbol, timeframe="1Day", limit=1):
        return BarsResult(False, None, "Alpaca API credentials not configured")

    monkeypatch.setattr("app.pipeline.ondemand_gate.get_bars", fake_get_bars)

    result = await check_data_freshness("AAPL")

    assert result.ok is False
    assert "AAPL" in result.reason


# --- check_on_demand_gates (composition) -----------------------------------

@pytest.mark.asyncio
async def test_check_on_demand_gates_ok_when_everything_passes(db_session, monkeypatch):
    user = await _make_user(db_session)

    async def fake_get_bars(symbol, timeframe="1Day", limit=1):
        return _bars_ok()

    monkeypatch.setattr("app.pipeline.ondemand_gate.get_bars", fake_get_bars)

    result = await check_on_demand_gates(db_session, symbol="AAPL", user_id=user.id)

    assert result.ok is True


@pytest.mark.asyncio
async def test_check_on_demand_gates_fails_fast_on_rate_limit_before_touching_the_network(db_session, monkeypatch):
    user = await _make_user(db_session)
    for _ in range(ON_DEMAND_RATE_LIMIT_PER_HOUR):
        await create_run(db_session, symbol="AAPL", source="manual", user_id=user.id)

    async def fail_if_called(*args, **kwargs):
        raise AssertionError("data-freshness check should not run once rate limiting already rejected the request")

    monkeypatch.setattr("app.pipeline.ondemand_gate.get_bars", fail_if_called)

    result = await check_on_demand_gates(db_session, symbol="AAPL", user_id=user.id)

    assert result.ok is False
    assert "rate limit" in result.reason.lower()


@pytest.mark.asyncio
async def test_check_on_demand_gates_checks_budget_before_data_freshness(db_session, monkeypatch):
    now = datetime.now(UTC)
    db_session.add(LlmSpend(
        id=uuid.uuid4(), purpose="director_synthesis", model="claude-sonnet-5", status="completed",
        estimated_cost_usd=Decimal("10.00"), actual_cost_usd=Decimal("10.00"),
        tokens_in=1000, tokens_out=1000, created_at=now, updated_at=now,
    ))
    await db_session.commit()
    user = await _make_user(db_session)

    async def fail_if_called(*args, **kwargs):
        raise AssertionError("data-freshness check should not run once the budget check already rejected the request")

    monkeypatch.setattr("app.pipeline.ondemand_gate.get_bars", fail_if_called)

    result = await check_on_demand_gates(db_session, symbol="AAPL", user_id=user.id)

    assert result.ok is False
    assert "budget" in result.reason.lower()
