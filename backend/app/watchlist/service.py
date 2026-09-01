"""Watchlist service — PRD D43/FR-5001. Spec: APEXTR-INFRA-013."""
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.market.service import resolve_and_check_symbol
from app.watchlist.models import WatchlistItem


@dataclass(frozen=True)
class AddItemResult:
    ok: bool
    item: WatchlistItem | None = None
    reason: str | None = None
    source: str | None = None  # SymbolLookupResult.source, so callers can tell a business-rule rejection from a transient provider outage


async def add_item(session: AsyncSession, user_id: uuid.UUID, symbol: str) -> AddItemResult:
    lookup = await resolve_and_check_symbol(symbol)
    if not lookup.eligible:
        return AddItemResult(ok=False, reason=lookup.reason, source=lookup.source)

    existing = (await session.execute(
        select(WatchlistItem).where(WatchlistItem.user_id == user_id, WatchlistItem.symbol == symbol)
    )).scalar_one_or_none()
    if existing is not None:
        return AddItemResult(ok=False, reason="already on watchlist")

    now = datetime.now(UTC)
    item = WatchlistItem(id=uuid.uuid4(), user_id=user_id, symbol=symbol, created_at=now, updated_at=now)
    session.add(item)
    try:
        await session.commit()
    except IntegrityError:
        # Concurrent add of the same (user_id, symbol) — the pre-check above
        # can't fully close this window, so the unique constraint is the real
        # guard; treat it the same as the pre-check's own duplicate result.
        await session.rollback()
        return AddItemResult(ok=False, reason="already on watchlist")
    await session.refresh(item)
    return AddItemResult(ok=True, item=item)


@dataclass(frozen=True)
class RemoveItemResult:
    ok: bool
    reason: str | None = None


async def remove_item(session: AsyncSession, user_id: uuid.UUID, symbol: str) -> RemoveItemResult:
    item = (await session.execute(
        select(WatchlistItem).where(WatchlistItem.user_id == user_id, WatchlistItem.symbol == symbol)
    )).scalar_one_or_none()
    if item is None:
        return RemoveItemResult(ok=False, reason="not found")

    await session.delete(item)
    await session.commit()
    return RemoveItemResult(ok=True)


async def list_items(session: AsyncSession, user_id: uuid.UUID) -> list[WatchlistItem]:
    return list((await session.execute(
        select(WatchlistItem).where(WatchlistItem.user_id == user_id).order_by(WatchlistItem.created_at)
    )).scalars().all())


@dataclass(frozen=True)
class SetMonitoringResult:
    ok: bool
    item: WatchlistItem | None = None
    reason: str | None = None


async def set_monitoring(session: AsyncSession, user_id: uuid.UUID, symbol: str, enabled: bool) -> SetMonitoringResult:
    item = (await session.execute(
        select(WatchlistItem).where(WatchlistItem.user_id == user_id, WatchlistItem.symbol == symbol)
    )).scalar_one_or_none()
    if item is None:
        return SetMonitoringResult(ok=False, reason="not found")

    item.continuous_monitoring_enabled = enabled
    item.updated_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(item)
    return SetMonitoringResult(ok=True, item=item)
