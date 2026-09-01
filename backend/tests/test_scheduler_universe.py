"""Scheduler universe — PRD FR-5001. Spec: APEXTR-INFRA-014."""
import uuid
from datetime import UTC, datetime

import pytest

from app.auth.models import User
from app.auth.security import hash_password
from app.scheduler.universe import get_scheduler_universe
from app.watchlist.models import WatchlistItem


def _now():
    return datetime.now(UTC)


async def _make_user(db_session, email="scheduler-universe-user@example.com"):
    user = User(email=email, password_hash=hash_password("a-long-enough-password"), created_at=_now())
    db_session.add(user)
    await db_session.flush()
    return user


async def _add_watchlist_item(db_session, user_id, symbol, monitoring_enabled=True):
    db_session.add(WatchlistItem(
        id=uuid.uuid4(), user_id=user_id, symbol=symbol, continuous_monitoring_enabled=monitoring_enabled,
        created_at=_now(), updated_at=_now(),
    ))
    await db_session.flush()


@pytest.mark.asyncio
async def test_universe_includes_monitored_watchlist_symbols(db_session):
    user = await _make_user(db_session)
    await _add_watchlist_item(db_session, user.id, "AAPL")

    universe = await get_scheduler_universe(db_session)

    assert "AAPL" in universe


@pytest.mark.asyncio
async def test_universe_excludes_opted_out_watchlist_symbols(db_session):
    user = await _make_user(db_session)
    await _add_watchlist_item(db_session, user.id, "TSLA", monitoring_enabled=False)

    universe = await get_scheduler_universe(db_session)

    assert "TSLA" not in universe


@pytest.mark.asyncio
async def test_universe_deduplicates_a_symbol_watched_by_multiple_users(db_session):
    user_a = await _make_user(db_session, email="scheduler-universe-a@example.com")
    user_b = await _make_user(db_session, email="scheduler-universe-b@example.com")
    await _add_watchlist_item(db_session, user_a.id, "AAPL")
    await _add_watchlist_item(db_session, user_a.id, "MSFT")
    await _add_watchlist_item(db_session, user_b.id, "AAPL")
    await _add_watchlist_item(db_session, user_b.id, "MSFT")

    universe = await get_scheduler_universe(db_session)

    assert universe == {"AAPL", "MSFT"}


@pytest.mark.asyncio
async def test_universe_is_empty_with_no_watchlist_items_and_no_open_positions(db_session):
    universe = await get_scheduler_universe(db_session)
    assert universe == set()
