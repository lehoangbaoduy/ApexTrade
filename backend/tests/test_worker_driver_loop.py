"""Worker driver-loop glue — Spec: APEXTR-INFRA-023.

_drive_one_queued_run and _drain_queued_runs are unit-tested here, mirroring
the existing precedent in this module (worker_main.py's monitor-side
while-True loop and _run_one_cycle have no test file either — the composable
per-cycle unit is the testable surface; the infinite asyncio.gather wrapper
is process glue). Uses a real sessionmaker against the test database (not
the db_session fixture) because _drive_one_queued_run opens its own session
per call, same as production usage from main().

_drain_queued_runs regression (security review, MEDIUM-02): the driver loop
used to drain every QUEUED run before sleeping, with no upper bound. With no
rate limiting yet on the create-run REST endpoint (PRD §15.7, tracked as a
separate follow-up spec — see docs/IMPLEMENTATION_PLAN.md), an unbounded
drain would let a burst of queued runs monopolize the worker process
indefinitely before the slower monitor loop ever got a turn. A per-cycle cap
narrows that blast radius now, independent of when the rate-limit spec lands.
"""
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.pipeline.service import create_run
from app.scheduler.worker_main import _drain_queued_runs, _drive_one_queued_run
from tests.conftest import _test_database_url


@pytest.mark.asyncio
async def test_drive_one_queued_run_returns_false_when_nothing_queued(_schema):
    engine = create_async_engine(_test_database_url())
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    try:
        assert await _drive_one_queued_run(sessionmaker) is False
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_drive_one_queued_run_claims_and_drives_a_queued_run(_schema, monkeypatch):
    engine = create_async_engine(_test_database_url())
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with sessionmaker() as setup_session:
            run = await create_run(setup_session, symbol="AAPL", source="event")

        drove = {"called": False}

        async def fake_run_pipeline_stages(session, run_id, symbol, user_id=None):
            drove["called"] = True
            assert run_id == run.id
            assert symbol == "AAPL"

        monkeypatch.setattr("app.scheduler.worker_main.run_pipeline_stages", fake_run_pipeline_stages)

        result = await _drive_one_queued_run(sessionmaker)

        assert result is True
        assert drove["called"] is True
    finally:
        async with sessionmaker() as session:
            await session.execute(text("DELETE FROM pipeline_stages"))
            await session.execute(text("DELETE FROM pipeline_runs"))
            await session.commit()
        await engine.dispose()


@pytest.mark.asyncio
async def test_drain_queued_runs_stops_after_max_runs_even_if_more_remain(monkeypatch):
    call_count = {"n": 0}

    async def fake_drive_one(sessionmaker):
        call_count["n"] += 1
        return True  # pretend there is always more work queued

    monkeypatch.setattr("app.scheduler.worker_main._drive_one_queued_run", fake_drive_one)

    drained = await _drain_queued_runs(sessionmaker=None, max_runs=3)

    assert drained == 3
    assert call_count["n"] == 3


@pytest.mark.asyncio
async def test_drain_queued_runs_stops_early_when_nothing_left_queued(monkeypatch):
    async def fake_drive_one(sessionmaker):
        return False

    monkeypatch.setattr("app.scheduler.worker_main._drive_one_queued_run", fake_drive_one)

    drained = await _drain_queued_runs(sessionmaker=None, max_runs=10)

    assert drained == 0
