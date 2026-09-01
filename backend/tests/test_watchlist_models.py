"""Watchlist persistence — PRD D43/FR-5001, Engineering Handoff §6.2. Spec: APEXTR-INFRA-012."""
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.auth.models import User
from app.auth.security import hash_password
from app.watchlist.models import WatchlistItem


def _now():
    return datetime.now(UTC)


async def _make_user(db_session, email="watchlist-user@example.com"):
    user = User(email=email, password_hash=hash_password("a-long-enough-password"), created_at=_now())
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.mark.asyncio
async def test_watchlist_item_round_trips_with_monitoring_enabled_by_default(db_session):
    user = await _make_user(db_session)

    item = WatchlistItem(id=uuid.uuid4(), user_id=user.id, symbol="AAPL", created_at=_now(), updated_at=_now())
    db_session.add(item)
    await db_session.flush()

    row = (await db_session.execute(select(WatchlistItem).where(WatchlistItem.id == item.id))).scalar_one()
    assert row.symbol == "AAPL"
    assert row.continuous_monitoring_enabled is True


@pytest.mark.asyncio
async def test_watchlist_item_can_disable_monitoring(db_session):
    user = await _make_user(db_session)

    item = WatchlistItem(
        id=uuid.uuid4(), user_id=user.id, symbol="TSLA", continuous_monitoring_enabled=False,
        created_at=_now(), updated_at=_now(),
    )
    db_session.add(item)
    await db_session.flush()

    row = (await db_session.execute(select(WatchlistItem).where(WatchlistItem.id == item.id))).scalar_one()
    assert row.continuous_monitoring_enabled is False


@pytest.mark.asyncio
async def test_watchlist_item_rejects_duplicate_symbol_for_the_same_user(db_session):
    user = await _make_user(db_session)

    db_session.add(WatchlistItem(id=uuid.uuid4(), user_id=user.id, symbol="AAPL", created_at=_now(), updated_at=_now()))
    await db_session.flush()

    db_session.add(WatchlistItem(id=uuid.uuid4(), user_id=user.id, symbol="AAPL", created_at=_now(), updated_at=_now()))
    with pytest.raises(IntegrityError):
        await db_session.flush()


@pytest.mark.asyncio
async def test_watchlist_item_allows_the_same_symbol_for_different_users(db_session):
    user_a = await _make_user(db_session, email="watchlist-user-a@example.com")
    user_b = await _make_user(db_session, email="watchlist-user-b@example.com")

    db_session.add(WatchlistItem(id=uuid.uuid4(), user_id=user_a.id, symbol="AAPL", created_at=_now(), updated_at=_now()))
    db_session.add(WatchlistItem(id=uuid.uuid4(), user_id=user_b.id, symbol="AAPL", created_at=_now(), updated_at=_now()))
    await db_session.flush()

    rows = (await db_session.execute(select(WatchlistItem).where(WatchlistItem.symbol == "AAPL"))).scalars().all()
    assert len(rows) == 2
