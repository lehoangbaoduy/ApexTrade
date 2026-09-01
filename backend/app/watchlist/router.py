"""Watchlist REST endpoints — Engineering Handoff §6.2. Spec: APEXTR-INFRA-013."""
from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.db.base import get_session
from app.watchlist.models import WatchlistItem
from app.watchlist.schemas import (
    SYMBOL_PATTERN,
    AddWatchlistItemRequest,
    UpdateMonitoringRequest,
    WatchlistItemResponse,
    WatchlistResponse,
)
from app.watchlist.service import add_item, list_items, remove_item, set_monitoring

router = APIRouter()


def _item_response(item: WatchlistItem) -> WatchlistItemResponse:
    return WatchlistItemResponse(
        symbol=item.symbol, continuous_monitoring_enabled=item.continuous_monitoring_enabled,
        created_at=item.created_at,
    )


@router.get("/api/me/watchlist", response_model=WatchlistResponse)
async def list_watchlist_route(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> WatchlistResponse:
    items = await list_items(session, user_id=user.id)
    return WatchlistResponse(items=[_item_response(i) for i in items])


@router.post("/api/me/watchlist/items", response_model=WatchlistItemResponse, status_code=status.HTTP_201_CREATED)
async def add_watchlist_item_route(
    body: AddWatchlistItemRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> WatchlistItemResponse:
    result = await add_item(session, user_id=user.id, symbol=body.symbol.upper())
    if not result.ok:
        if result.reason == "already on watchlist":
            raise HTTPException(status.HTTP_409_CONFLICT, result.reason)
        if result.source == "unavailable":
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, result.reason)
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, result.reason)
    assert result.item is not None  # ok=True always carries the inserted item
    return _item_response(result.item)


@router.delete("/api/me/watchlist/items/{symbol}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_watchlist_item_route(
    symbol: str = Path(..., pattern=SYMBOL_PATTERN),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    result = await remove_item(session, user_id=user.id, symbol=symbol.upper())
    if not result.ok:
        raise HTTPException(status.HTTP_404_NOT_FOUND, result.reason)


@router.put("/api/me/watchlist/items/{symbol}/monitoring", response_model=WatchlistItemResponse)
async def set_monitoring_route(
    body: UpdateMonitoringRequest,
    symbol: str = Path(..., pattern=SYMBOL_PATTERN),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> WatchlistItemResponse:
    result = await set_monitoring(session, user_id=user.id, symbol=symbol.upper(), enabled=body.enabled)
    if not result.ok:
        raise HTTPException(status.HTTP_404_NOT_FOUND, result.reason)
    assert result.item is not None  # ok=True always carries the updated item
    return _item_response(result.item)
