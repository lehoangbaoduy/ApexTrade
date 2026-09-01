"""Circuit breaker service — PRD §17.7. Spec: APEXTR-INFRA-037.

Current status derives from the most recent CircuitBreakerEvent row (no
rows = never tripped = ACTIVE), mirroring health.py's existing
"most-recent-row" idiom rather than a single mutable state row —
"restart preserves halt state" falls out for free from real Postgres
persistence, not any extra mechanism.

blocks_action is a pure function: HALTED blocks exposure-increasing
actions but must still allow risk-reducing/exit actions (PRD §17.7's
"allows risk-reducing close/exit" clause) — this is the Phase 3 exit
criterion's "exit order remains possible" requirement, verified here at
the gating-function level since no real order-execution surface exists
yet to test end-to-end against.
"""
import uuid
from datetime import UTC, datetime

import pytest

from app.pipeline.models import PipelineRun
from app.risk.circuit_breaker import (
    EXPOSURE_INCREASING,
    EXPOSURE_REDUCING,
    blocks_action,
    clear,
    get_breaker_status,
    trigger,
)
from app.risk.models import CircuitBreakerEvent


async def _make_run(db_session, symbol="AAPL"):
    run = PipelineRun(
        id=uuid.uuid4(), symbol=symbol, source="manual", status="QUEUED", config_revision=1,
        created_at=datetime.now(UTC), updated_at=datetime.now(UTC),
    )
    db_session.add(run)
    await db_session.flush()
    return run


@pytest.mark.asyncio
async def test_get_breaker_status_defaults_to_active_when_no_events_exist(db_session):
    status = await get_breaker_status(db_session)

    assert status.status == "ACTIVE"
    assert status.reason is None


@pytest.mark.asyncio
async def test_trigger_writes_a_triggered_event_and_status_becomes_halted(db_session):
    run = await _make_run(db_session)

    await trigger(db_session, reason="Compliance hard-rule failure", run_id=run.id)
    status = await get_breaker_status(db_session)

    assert status.status == "HALTED"
    assert status.reason == "Compliance hard-rule failure"


@pytest.mark.asyncio
async def test_trigger_rejects_an_empty_reason(db_session):
    run = await _make_run(db_session)

    with pytest.raises(ValueError):
        await trigger(db_session, reason="", run_id=run.id)


@pytest.mark.asyncio
async def test_clear_rejects_an_empty_reason(db_session):
    run = await _make_run(db_session)
    await trigger(db_session, reason="Compliance hard-rule failure", run_id=run.id)

    with pytest.raises(ValueError):
        await clear(db_session, reason="", user_id=None)


@pytest.mark.asyncio
async def test_get_breaker_status_is_deterministic_when_timestamps_tie(db_session):
    # Two events can share a created_at timestamp (same-millisecond writes);
    # ORDER BY on a tied column alone is undefined order in Postgres, which
    # would make "most recent event wins" non-deterministic — code review
    # flagged this. id DESC is the documented, deterministic tiebreak.
    now = datetime.now(UTC)
    id_low = uuid.UUID(int=1)
    id_high = uuid.UUID(int=2)
    triggered = CircuitBreakerEvent(
        id=id_low, event_type="TRIGGERED", reason="first",
        triggered_by_run_id=None, cleared_by_user_id=None, created_at=now,
    )
    cleared = CircuitBreakerEvent(
        id=id_high, event_type="CLEARED", reason="second",
        triggered_by_run_id=None, cleared_by_user_id=None, created_at=now,
    )
    db_session.add_all([triggered, cleared])
    await db_session.commit()

    first_call = await get_breaker_status(db_session)
    second_call = await get_breaker_status(db_session)

    assert first_call == second_call
    assert first_call.status == "ACTIVE"  # id_high (the CLEARED row) wins the tiebreak


@pytest.mark.asyncio
async def test_clear_writes_a_cleared_event_and_status_returns_to_active(db_session):
    run = await _make_run(db_session)
    await trigger(db_session, reason="Compliance hard-rule failure", run_id=run.id)

    await clear(db_session, reason="Reviewed and confirmed safe to resume", user_id=None)
    status = await get_breaker_status(db_session)

    assert status.status == "ACTIVE"


def test_blocks_action_allows_exposure_reducing_action_while_halted():
    assert blocks_action(EXPOSURE_REDUCING, "HALTED") is False


def test_blocks_action_blocks_exposure_increasing_action_while_halted():
    assert blocks_action(EXPOSURE_INCREASING, "HALTED") is True


def test_blocks_action_allows_everything_when_active():
    assert blocks_action(EXPOSURE_INCREASING, "ACTIVE") is False
    assert blocks_action(EXPOSURE_REDUCING, "ACTIVE") is False


def test_blocks_action_fails_closed_on_an_unrecognized_action_type():
    # A typo'd or hand-written action_type (rather than the exported
    # EXPOSURE_INCREASING/EXPOSURE_REDUCING constants) must never silently
    # fall through to "not blocked" — that would fail OPEN on a real
    # trading-halt safety gate. Flagged CRITICAL by code review.
    with pytest.raises(ValueError):
        blocks_action("SOME_TYPO", "HALTED")


def test_blocks_action_fails_closed_on_an_unrecognized_status():
    with pytest.raises(ValueError):
        blocks_action(EXPOSURE_INCREASING, "PAUSED")
