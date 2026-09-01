import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config_.service import get_or_create_org_config
from app.cost.models import LlmSpend
from app.cost.pricing import StalePricingError, UnknownModelError, estimate_cost_usd
from app.cost.state_machine import LLM_SPEND_LIFECYCLE

# Spend counts toward the monthly cap from the moment it's reserved, not only
# once actual cost is recorded — an in-flight call must not let a second
# concurrent reservation blow past the hard cap (PRD §22.5 preflight order:
# estimate -> compare cap -> reserve -> call -> record actual -> release).
SPEND_COUNTING_STATUSES = ("reserved", "completed")

# A reservation that's never completed or released (e.g. the process crashes
# mid-call) stays counted against the cap indefinitely — deliberately: this
# fails toward under-spending the budget, never toward silently allowing it
# to be exceeded. An auto-release job for stale reservations is a Phase 1+
# concern once real callers exist (nothing reserves anything yet in Phase 0).

# Postgres transaction-scoped advisory lock key for serializing concurrent
# reserve_spend calls against the same monthly cap (security review finding:
# the read-then-insert cap check is otherwise a TOCTOU race — two concurrent
# reservations can each read a stale "under cap" total and both commit,
# jointly exceeding the hard $10 cap). Held only for the reserving
# transaction's lifetime and released automatically on commit/rollback.
_BUDGET_RESERVATION_LOCK_KEY = "apextrade_llm_spend_monthly_reservation"


@dataclass(frozen=True)
class ReservationResult:
    ok: bool
    spend: LlmSpend | None
    reason: str | None = None


@dataclass(frozen=True)
class BudgetStatus:
    spent_usd: Decimal
    cap_usd: Decimal
    remaining_usd: Decimal
    exhausted: bool


def _month_start(as_of: datetime) -> datetime:
    return as_of.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def _next_month_start(month_start: datetime) -> datetime:
    # +32 days always overshoots into the following month regardless of the
    # current month's length; snapping to day=1 lands exactly on its start.
    return (month_start + timedelta(days=32)).replace(day=1)


async def get_monthly_spend_usd(session: AsyncSession, as_of: datetime | None = None) -> Decimal:
    as_of = as_of or datetime.now(UTC)
    start = _month_start(as_of)
    end = _next_month_start(start)

    rows = (
        (
            await session.execute(
                select(LlmSpend).where(
                    LlmSpend.created_at >= start,
                    LlmSpend.created_at < end,
                    LlmSpend.status.in_(SPEND_COUNTING_STATUSES),
                )
            )
        )
        .scalars()
        .all()
    )

    total = Decimal("0")
    for row in rows:
        if row.status == "completed" and row.actual_cost_usd is not None:
            total += row.actual_cost_usd
        else:
            total += row.estimated_cost_usd
    return total


async def get_budget_status(session: AsyncSession, as_of: datetime | None = None) -> BudgetStatus:
    org_config = await get_or_create_org_config(session)
    # budget_policy is a JSON column: the cap round-trips through Postgres
    # JSON as a Python float. Decimal(str(...)) — not Decimal(...) directly
    # — is required here to avoid reintroducing binary float error into a
    # cap comparison.
    cap = Decimal(str(org_config.budget_policy["anthropic_monthly_budget_usd_cap"]))
    spent = await get_monthly_spend_usd(session, as_of=as_of)
    remaining = cap - spent
    if remaining < 0:
        remaining = Decimal("0")
    return BudgetStatus(spent_usd=spent, cap_usd=cap, remaining_usd=remaining, exhausted=spent >= cap)


async def reserve_spend(
    session: AsyncSession,
    purpose: str,
    model: str,
    estimated_tokens_in: int,
    estimated_tokens_out: int,
    user_id: uuid.UUID | None = None,
) -> ReservationResult:
    estimated_cost = estimate_cost_usd(model, estimated_tokens_in, estimated_tokens_out)

    # Ensure org config exists *before* acquiring the lock below.
    # get_or_create_org_config commits internally on the very first-ever
    # call (to resolve its own creation race) — if that commit happened
    # after the advisory lock was taken, it would end the transaction and
    # silently release the lock early, before the actual reservation
    # insert. Calling it here first guarantees get_budget_status's own
    # lookup below only reads (no commit), so the lock's transaction stays
    # open through to this function's final commit.
    await get_or_create_org_config(session)

    # Serialize concurrent reservations against the same monthly cap: any
    # other transaction calling reserve_spend blocks here until this one
    # commits or rolls back, so the budget-status read below can never be
    # stale relative to another in-flight reservation.
    await session.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": _BUDGET_RESERVATION_LOCK_KEY})

    status = await get_budget_status(session)
    if status.spent_usd + estimated_cost > status.cap_usd:
        return ReservationResult(False, None, "monthly Anthropic hard cap would be exceeded")

    now = datetime.now(UTC)
    row = LlmSpend(
        purpose=purpose,
        model=model,
        status="reserved",
        estimated_cost_usd=estimated_cost,
        actual_cost_usd=None,
        tokens_in=None,
        tokens_out=None,
        cache_tokens=None,
        user_id=user_id,
        created_at=now,
        updated_at=now,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return ReservationResult(True, row)


async def record_actual(
    session: AsyncSession, spend_id: uuid.UUID, tokens_in: int, tokens_out: int, cache_tokens: int = 0
) -> LlmSpend:
    # FOR UPDATE: locks this specific row so a concurrent record_actual/
    # release_reservation call on the same spend_id blocks instead of racing
    # the state-machine transition below.
    row = await session.get(LlmSpend, spend_id, with_for_update=True)
    if row is None:
        raise ValueError(f"no llm_spend row with id {spend_id}")

    row.status = LLM_SPEND_LIFECYCLE.transition(row.status, "completed")
    row.tokens_in = tokens_in
    row.tokens_out = tokens_out
    # cache_tokens is recorded for audit/telemetry but deliberately NOT
    # priced here: PRD §11.1's LLMResult.cache_tokens is a single combined
    # figure, but Anthropic bills cache writes (~1.25-2x base input price)
    # and cache reads (~0.1x base input price) very differently — pricing
    # this accurately needs that write/read split, which isn't available
    # until Phase 1 wires up real Claude calls and can read
    # cache_creation_input_tokens/cache_read_input_tokens directly from the
    # SDK response. Estimating with an assumed split now would itself be a
    # fabricated number, not a fix.
    row.cache_tokens = cache_tokens
    try:
        row.actual_cost_usd = estimate_cost_usd(row.model, tokens_in, tokens_out)
    except (StalePricingError, UnknownModelError):
        # The real call already happened and was billed — actual_cost_usd is
        # the ledger's authoritative, load-bearing value (get_monthly_spend_usd
        # reads it directly for 'completed' rows), unlike
        # LLMResult.estimated_cost_usd which is purely informational. Falling
        # back to Decimal("0") would understate real spend, the wrong
        # direction for a safety cap. The row's own already-computed,
        # already-counted estimated_cost_usd is the honest fallback.
        row.actual_cost_usd = row.estimated_cost_usd
    row.updated_at = datetime.now(UTC)

    await session.commit()
    await session.refresh(row)
    return row


async def release_reservation(session: AsyncSession, spend_id: uuid.UUID) -> LlmSpend:
    row = await session.get(LlmSpend, spend_id, with_for_update=True)
    if row is None:
        raise ValueError(f"no llm_spend row with id {spend_id}")

    row.status = LLM_SPEND_LIFECYCLE.transition(row.status, "released")
    row.updated_at = datetime.now(UTC)

    await session.commit()
    await session.refresh(row)
    return row
