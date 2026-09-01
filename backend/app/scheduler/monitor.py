"""Local lightweight monitor — PRD §15.1/§15.2. Spec: APEXTR-INFRA-014.

Honest scope: app.market.providers.alpaca.get_bars is daily-resolution only
(no intraday endpoint exists in this codebase), so check_symbol_for_material_move
detects day-over-day moves polled on the configured cadence, not true
real-time price moves.
"""
from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession

from app.config_.service import get_or_create_org_config
from app.market.providers.alpaca import get_bars
from app.pipeline.service import create_run, has_active_run, lock_symbol_for_run_creation
from app.scheduler.universe import get_scheduler_universe

# No OrganizationConfig field exists for a per-symbol material-move
# threshold, and adding one is out of scope for this milestone (no config
# surface was requested) — a named constant instead of a magic number.
MATERIAL_MOVE_THRESHOLD_PCT = 3.0


@dataclass(frozen=True)
class MaterialMoveCheck:
    symbol: str
    material: bool
    pct_change: float | None = None
    reason: str | None = None


async def check_symbol_for_material_move(symbol: str) -> MaterialMoveCheck:
    bars_result = await get_bars(symbol, limit=2)
    if not bars_result.ok or bars_result.bars is None or len(bars_result.bars) < 2:
        return MaterialMoveCheck(symbol=symbol, material=False, reason="insufficient bars data")

    # get_bars' return order isn't a documented guarantee (the adapter just
    # passes the upstream JSON array through) — sort by timestamp ourselves
    # rather than trusting bars[-1] to be the latest.
    bars_ascending = sorted(bars_result.bars, key=lambda bar: bar["t"])
    previous_close = bars_ascending[-2]["c"]
    latest_close = bars_ascending[-1]["c"]
    if previous_close == 0:
        return MaterialMoveCheck(symbol=symbol, material=False, reason="prior close is zero")

    pct_change = (latest_close - previous_close) / previous_close * 100
    material = abs(pct_change) >= MATERIAL_MOVE_THRESHOLD_PCT
    return MaterialMoveCheck(symbol=symbol, material=material, pct_change=pct_change)


@dataclass(frozen=True)
class MonitorRunResult:
    checked: list[str] = field(default_factory=list)
    triggered: list[str] = field(default_factory=list)
    skipped_already_running: list[str] = field(default_factory=list)


async def run_monitor_once(session: AsyncSession) -> MonitorRunResult:
    # Resolved once, up front, before any lock_symbol_for_run_creation call
    # below: get_or_create_org_config commits internally on a truly
    # first-ever call (to resolve its own creation race), and create_run
    # calls it internally too. If that commit happened *inside* an
    # already-held per-symbol lock's transaction instead, it would end that
    # transaction early and release the lock before the check-then-create
    # sequence it's meant to protect — mirrors create_or_join_run's
    # identical ordering rationale in pipeline/service.py.
    await get_or_create_org_config(session)

    universe = await get_scheduler_universe(session)
    checked, triggered, skipped = [], [], []

    for symbol in sorted(universe):
        checked.append(symbol)
        check = await check_symbol_for_material_move(symbol)
        if not check.material:
            continue

        # Security review (APEXTR-INFRA-024): serializes this
        # check-then-act against create_or_join_run's on-demand path (and
        # against another scheduler cycle) for the same symbol, so a
        # material-move trigger and a user's "Run Committee" click can never
        # both slip through and create independent, both-billing runs. The
        # commit in the finally block ends this symbol's transaction (and
        # releases the lock) before the next symbol is considered,
        # regardless of which branch below was taken — has_active_run and a
        # skipped/non-material symbol never call session.commit() on their
        # own, so without this the lock would otherwise sit held until
        # whatever the next symbol that actually creates a run happens to be.
        await lock_symbol_for_run_creation(session, symbol)
        try:
            if await has_active_run(session, symbol):
                skipped.append(symbol)
                continue

            await create_run(session, symbol=symbol, source="event")
            triggered.append(symbol)
        finally:
            await session.commit()

    return MonitorRunResult(checked=checked, triggered=triggered, skipped_already_running=skipped)
