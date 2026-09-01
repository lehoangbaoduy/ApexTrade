"""Scheduler universe — PRD FR-5001. Spec: APEXTR-INFRA-014."""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.watchlist.models import WatchlistItem


def _get_org_open_position_symbols() -> set[str]:
    """No Portfolio/Position table exists yet (Phase 4 — Trading & Shared
    Ledger). Returns an honest empty set rather than fabricating positions;
    the union in get_scheduler_universe doesn't need to change once Phase 4
    lands a real source."""
    return set()


async def get_scheduler_universe(session: AsyncSession) -> set[str]:
    """PRD FR-5001: the union of org open positions and personal-watchlist
    symbols for which at least one user has not opted out of continuous
    monitoring."""
    rows = (await session.execute(
        select(WatchlistItem.symbol).where(WatchlistItem.continuous_monitoring_enabled.is_(True)).distinct()
    )).scalars().all()
    return set(rows) | _get_org_open_position_symbols()
