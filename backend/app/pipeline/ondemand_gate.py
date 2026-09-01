"""On-demand Committee request gating — PRD §15.3/§15.5/§15.7. Spec: APEXTR-INFRA-025.

Explicit "Run Committee" requests bypass cadence but must still respect hard
budget and data constraints (§15.3). This module is that gate, applied only
to the manual on-demand path — scheduler/event-sourced runs are a different
code path (their own has_active_run guard, plus the material-move check
itself already requires live bars data to have determined materiality).

Data freshness deliberately does NOT read the ProviderHealth table
(app/market/models.py, app/market/health.py): record_probe_result
(app/market/service.py) has no production callers anywhere in this
codebase, so every ProviderHealth row would forever read "never probed" —
gating on it would reject every on-demand request unconditionally, which
would itself be a fabrication (a "data freshness" gate that always fires
regardless of actual data state). A live get_bars(symbol) call is the only
honest signal available this phase, mirroring the existing
check_symbol_for_material_move pattern in scheduler/monitor.py.
"""
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.cost.service import get_budget_status
from app.market.providers.alpaca import get_bars
from app.pipeline.models import PipelineRun

# PRD §15.7: 10 on-demand requests/user/hour.
ON_DEMAND_RATE_LIMIT_PER_HOUR = 10
RATE_LIMIT_WINDOW_SECONDS = 3600


@dataclass(frozen=True)
class GateResult:
    ok: bool
    reason: str | None = None


async def check_rate_limit(session: AsyncSession, user_id: uuid.UUID) -> GateResult:
    cutoff = datetime.now(UTC) - timedelta(seconds=RATE_LIMIT_WINDOW_SECONDS)
    # Counts both original and JOINED rows for this user: a joined request
    # still consumed the user's on-demand quota even though it didn't spawn
    # independent work.
    count = (await session.execute(
        select(func.count()).select_from(PipelineRun).where(
            PipelineRun.source == "manual",
            PipelineRun.user_id == user_id,
            PipelineRun.created_at >= cutoff,
        )
    )).scalar_one()
    if count >= ON_DEMAND_RATE_LIMIT_PER_HOUR:
        return GateResult(
            ok=False,
            reason=f"on-demand request rate limit exceeded ({ON_DEMAND_RATE_LIMIT_PER_HOUR}/hour)",
        )
    return GateResult(ok=True)


async def check_budget(session: AsyncSession) -> GateResult:
    status = await get_budget_status(session)
    if status.exhausted:
        return GateResult(ok=False, reason="monthly Anthropic budget exhausted; on-demand Committee runs are paused")
    return GateResult(ok=True)


async def check_data_freshness(symbol: str) -> GateResult:
    bars_result = await get_bars(symbol, limit=1)
    if not bars_result.ok:
        reason = bars_result.degraded_reason or "market data provider unavailable"
        return GateResult(ok=False, reason=f"market data currently unavailable for {symbol}: {reason}")
    return GateResult(ok=True)


async def check_on_demand_gates(session: AsyncSession, symbol: str, user_id: uuid.UUID) -> GateResult:
    """Runs the three gates cheapest-first so a request that's going to be
    rejected anyway never pays for the network-calling freshness check."""
    rate_limit = await check_rate_limit(session, user_id)
    if not rate_limit.ok:
        return rate_limit

    budget = await check_budget(session)
    if not budget.ok:
        return budget

    return await check_data_freshness(symbol)
