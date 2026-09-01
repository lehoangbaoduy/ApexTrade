"""Circuit breaker service — PRD §17.7. Spec: APEXTR-INFRA-037.

Status is derived from the most recent CircuitBreakerEvent row, never
stored redundantly — see models.py's module docstring. This is what makes
"restart preserves halt state" (Phase 3 exit criterion) true for free: the
event log lives in real Postgres, not in-memory process state.

blocks_action is the pure function the exit criterion's "exit order remains
possible" clause is tested against: PRD §17.7 is explicit that HALTED
"blocks exposure-increasing orders" but "allows risk-reducing close/exit" —
an exposure-reducing action must never be blocked, halted or not.
"""
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.risk.models import CircuitBreakerEvent

# Public: APEXTR-INFRA-039's Risk Director stage is a real caller of
# blocks_action and must use these, not hand-typed string literals.
EXPOSURE_INCREASING = "EXPOSURE_INCREASING"
EXPOSURE_REDUCING = "EXPOSURE_REDUCING"
_VALID_ACTION_TYPES = (EXPOSURE_INCREASING, EXPOSURE_REDUCING)
_VALID_STATUSES = ("ACTIVE", "HALTED")


@dataclass(frozen=True)
class BreakerStatus:
    status: str  # "ACTIVE" | "HALTED"
    reason: str | None
    since: datetime | None


async def get_breaker_status(session: AsyncSession) -> BreakerStatus:
    # Secondary sort by id: two events can share a created_at timestamp
    # (same-millisecond writes), and ORDER BY on a tied column alone is
    # undefined order in Postgres — code-reviewer flagged this could
    # otherwise make "most recent event wins" non-deterministic.
    latest = (await session.execute(
        select(CircuitBreakerEvent)
        .order_by(CircuitBreakerEvent.created_at.desc(), CircuitBreakerEvent.id.desc())
        .limit(1)
    )).scalar_one_or_none()
    if latest is None:
        return BreakerStatus(status="ACTIVE", reason=None, since=None)
    status = "HALTED" if latest.event_type == "TRIGGERED" else "ACTIVE"
    reason = latest.reason if status == "HALTED" else None
    since = latest.created_at if status == "HALTED" else None
    return BreakerStatus(status=status, reason=reason, since=since)


async def trigger(session: AsyncSession, reason: str, run_id: uuid.UUID | None) -> CircuitBreakerEvent:
    if not reason:
        raise ValueError("A circuit breaker trip must record a real reason")
    event = CircuitBreakerEvent(
        id=uuid.uuid4(), event_type="TRIGGERED", reason=reason,
        triggered_by_run_id=run_id, cleared_by_user_id=None, created_at=datetime.now(UTC),
    )
    session.add(event)
    await session.commit()
    await session.refresh(event)
    return event


async def clear(session: AsyncSession, reason: str, user_id: uuid.UUID | None) -> CircuitBreakerEvent:
    # PRD §17.7: "Human clear remains required and must capture a reason."
    if not reason:
        raise ValueError("Clearing the circuit breaker requires a real reason")
    event = CircuitBreakerEvent(
        id=uuid.uuid4(), event_type="CLEARED", reason=reason,
        triggered_by_run_id=None, cleared_by_user_id=user_id, created_at=datetime.now(UTC),
    )
    session.add(event)
    await session.commit()
    await session.refresh(event)
    return event


def blocks_action(action_type: str, status: str) -> bool:
    # Fail closed on anything unrecognized — a typo'd or hand-written
    # action_type must never silently fall through to "not blocked" on a
    # real trading-halt safety gate. Flagged CRITICAL by code review.
    if status not in _VALID_STATUSES:
        raise ValueError(f"Unknown breaker status: {status!r}")
    if action_type not in _VALID_ACTION_TYPES:
        raise ValueError(f"Unknown action type: {action_type!r}")
    return status == "HALTED" and action_type == EXPOSURE_INCREASING
