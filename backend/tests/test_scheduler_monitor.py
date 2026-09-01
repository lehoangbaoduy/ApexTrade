"""Local lightweight monitor — PRD §15.1/§15.2. Spec: APEXTR-INFRA-014."""
import asyncio
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.models import User
from app.auth.security import hash_password
from app.market.providers.alpaca import BarsResult
from app.pipeline.models import PipelineRun
from app.pipeline.service import create_or_join_run, create_run
from app.scheduler.monitor import check_symbol_for_material_move, run_monitor_once
from app.watchlist.models import WatchlistItem
from tests.conftest import _test_database_url


def _now():
    return datetime.now(UTC)


async def _make_user(db_session, email="scheduler-monitor-user@example.com"):
    user = User(email=email, password_hash=hash_password("a-long-enough-password"), created_at=_now())
    db_session.add(user)
    await db_session.flush()
    return user


async def _add_watchlist_item(db_session, user_id, symbol):
    db_session.add(WatchlistItem(
        id=uuid.uuid4(), user_id=user_id, symbol=symbol, created_at=_now(), updated_at=_now(),
    ))
    await db_session.flush()


def _bars(*closes):
    return BarsResult(True, [{"t": "2026-08-2{}T00:00:00Z".format(i), "o": c, "h": c, "l": c, "c": c, "v": 100}
                              for i, c in enumerate(closes)])


def _bars_out_of_order(*closes_ascending):
    """Builds bars with correct ascending timestamps but returns them
    reversed (newest first) — used to confirm the monitor sorts by
    timestamp itself rather than trusting get_bars' return order."""
    ascending = _bars(*closes_ascending).bars
    return BarsResult(True, list(reversed(ascending)))


@pytest.mark.asyncio
async def test_check_symbol_flags_a_large_day_over_day_move(monkeypatch):
    async def fake_get_bars(symbol, timeframe="1Day", limit=100):
        return _bars(100.0, 110.0)

    monkeypatch.setattr("app.scheduler.monitor.get_bars", fake_get_bars)

    result = await check_symbol_for_material_move("AAPL")

    assert result.material is True
    assert result.pct_change == pytest.approx(10.0)


@pytest.mark.asyncio
async def test_check_symbol_does_not_flag_a_small_move(monkeypatch):
    async def fake_get_bars(symbol, timeframe="1Day", limit=100):
        return _bars(100.0, 100.5)

    monkeypatch.setattr("app.scheduler.monitor.get_bars", fake_get_bars)

    result = await check_symbol_for_material_move("AAPL")

    assert result.material is False


@pytest.mark.asyncio
async def test_check_symbol_never_flags_material_on_degraded_bars(monkeypatch):
    async def fake_get_bars(symbol, timeframe="1Day", limit=100):
        return BarsResult(False, None, "Alpaca bars request failed: ConnectError")

    monkeypatch.setattr("app.scheduler.monitor.get_bars", fake_get_bars)

    result = await check_symbol_for_material_move("AAPL")

    assert result.material is False
    assert result.pct_change is None


@pytest.mark.asyncio
async def test_check_symbol_flags_a_move_at_exactly_the_threshold(monkeypatch):
    async def fake_get_bars(symbol, timeframe="1Day", limit=100):
        return _bars(100.0, 103.0)  # exactly 3.0%, the >= boundary

    monkeypatch.setattr("app.scheduler.monitor.get_bars", fake_get_bars)

    result = await check_symbol_for_material_move("AAPL")

    assert result.material is True


@pytest.mark.asyncio
async def test_check_symbol_flags_a_large_downward_move(monkeypatch):
    async def fake_get_bars(symbol, timeframe="1Day", limit=100):
        return _bars(100.0, 90.0)

    monkeypatch.setattr("app.scheduler.monitor.get_bars", fake_get_bars)

    result = await check_symbol_for_material_move("AAPL")

    assert result.material is True
    assert result.pct_change == pytest.approx(-10.0)


@pytest.mark.asyncio
async def test_check_symbol_never_divides_by_a_zero_prior_close(monkeypatch):
    async def fake_get_bars(symbol, timeframe="1Day", limit=100):
        return _bars(0.0, 50.0)

    monkeypatch.setattr("app.scheduler.monitor.get_bars", fake_get_bars)

    result = await check_symbol_for_material_move("AAPL")

    assert result.material is False
    assert result.reason == "prior close is zero"


@pytest.mark.asyncio
async def test_check_symbol_sorts_bars_by_timestamp_before_comparing(monkeypatch):
    async def fake_get_bars(symbol, timeframe="1Day", limit=100):
        return _bars_out_of_order(100.0, 110.0)  # get_bars hands these back newest-first

    monkeypatch.setattr("app.scheduler.monitor.get_bars", fake_get_bars)

    result = await check_symbol_for_material_move("AAPL")

    assert result.material is True
    assert result.pct_change == pytest.approx(10.0)


@pytest.mark.asyncio
async def test_check_symbol_never_flags_material_with_fewer_than_two_bars(monkeypatch):
    async def fake_get_bars(symbol, timeframe="1Day", limit=100):
        return _bars(100.0)

    monkeypatch.setattr("app.scheduler.monitor.get_bars", fake_get_bars)

    result = await check_symbol_for_material_move("AAPL")

    assert result.material is False


@pytest.mark.asyncio
async def test_run_monitor_once_triggers_a_run_for_a_material_move(db_session, monkeypatch):
    user = await _make_user(db_session)
    await _add_watchlist_item(db_session, user.id, "AAPL")

    async def fake_get_bars(symbol, timeframe="1Day", limit=100):
        return _bars(100.0, 110.0)

    monkeypatch.setattr("app.scheduler.monitor.get_bars", fake_get_bars)

    result = await run_monitor_once(db_session)

    assert result.checked == ["AAPL"]
    assert result.triggered == ["AAPL"]
    assert result.skipped_already_running == []


@pytest.mark.asyncio
async def test_run_monitor_once_does_not_trigger_when_a_run_is_already_active(db_session, monkeypatch):
    user = await _make_user(db_session)
    await _add_watchlist_item(db_session, user.id, "AAPL")
    await create_run(db_session, symbol="AAPL", source="manual")

    async def fake_get_bars(symbol, timeframe="1Day", limit=100):
        return _bars(100.0, 110.0)

    monkeypatch.setattr("app.scheduler.monitor.get_bars", fake_get_bars)

    result = await run_monitor_once(db_session)

    assert result.triggered == []
    assert result.skipped_already_running == ["AAPL"]


@pytest.mark.asyncio
async def test_run_monitor_once_does_not_trigger_for_a_non_material_move(db_session, monkeypatch):
    user = await _make_user(db_session)
    await _add_watchlist_item(db_session, user.id, "AAPL")

    async def fake_get_bars(symbol, timeframe="1Day", limit=100):
        return _bars(100.0, 100.2)

    monkeypatch.setattr("app.scheduler.monitor.get_bars", fake_get_bars)

    result = await run_monitor_once(db_session)

    assert result.triggered == []
    assert result.skipped_already_running == []


@pytest.mark.asyncio
async def test_scheduler_and_on_demand_request_never_both_create_runs_for_the_same_symbol(monkeypatch, _schema):
    # Security review (APEXTR-INFRA-024): create_or_join_run's per-symbol
    # advisory lock only serializes against OTHER create_or_join_run calls.
    # The scheduler's own has_active_run-then-create_run sequence in
    # run_monitor_once is a completely separate, unguarded check-then-act —
    # a material-move-triggered scheduler run and a user's on-demand
    # "Run Committee" click for the same symbol at the same moment could
    # each see "nothing active yet" under READ COMMITTED and both create an
    # independent, both-billing run, defeating coalescing's entire purpose.
    # A 3%+ move (the scheduler's own trigger threshold) is exactly the
    # moment a human is also likely to manually request analysis, so this
    # isn't a rare edge case. Uses two genuinely independent
    # sessions/connections to actually exercise the cross-path race.
    engine = create_async_engine(_test_database_url())
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)

    async def fake_get_bars(symbol, timeframe="1Day", limit=100):
        return _bars(100.0, 110.0)  # a 10% move — comfortably material

    monkeypatch.setattr("app.scheduler.monitor.get_bars", fake_get_bars)

    async with sessionmaker() as setup_session:
        user = await _make_user(setup_session)
        await _add_watchlist_item(setup_session, user.id, "AAPL")
        # This race's actual trigger is narrower than symbol-level
        # contention alone: get_or_create_org_config commits internally
        # only on a truly first-ever call (to resolve its own creation
        # race — see config_/service.py), and create_run calls it
        # internally too. If that first-ever commit happens *inside* an
        # already-held lock_symbol_for_run_creation transaction, it ends
        # that transaction early and releases the lock before the rest of
        # the check-then-create sequence it was meant to protect — exactly
        # the same ordering bug create_or_join_run already avoids by
        # calling get_or_create_org_config before acquiring its lock.
        # Deleting any existing singleton row here (rather than hoping no
        # earlier test in this run created one) makes this test
        # deterministic regardless of execution order.
        await setup_session.execute(text("DELETE FROM config_revisions"))
        await setup_session.execute(text("DELETE FROM organization_config"))
        await setup_session.commit()

    async def scheduler_attempt():
        async with sessionmaker() as session:
            return await run_monitor_once(session)

    async def user_attempt():
        async with sessionmaker() as session:
            return await create_or_join_run(session, symbol="AAPL", source="manual")

    try:
        await asyncio.gather(scheduler_attempt(), user_attempt())

        async with sessionmaker() as verify_session:
            rows = (await verify_session.execute(
                select(PipelineRun).where(PipelineRun.symbol == "AAPL", PipelineRun.status != "JOINED")
            )).scalars().all()
        assert len(rows) == 1
    finally:
        async with sessionmaker() as session:
            await session.execute(text("DELETE FROM pipeline_stages"))
            await session.execute(text("DELETE FROM pipeline_runs"))
            await session.execute(text("DELETE FROM watchlist_items"))
            await session.execute(text("DELETE FROM users"))
            await session.commit()
        await engine.dispose()
