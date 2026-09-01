"""Watchlist service — Engineering Handoff §6.2. Spec: APEXTR-INFRA-013."""
from datetime import UTC, datetime

import pytest

from app.auth.models import User
from app.auth.security import hash_password
from app.market.service import SymbolLookupResult
from app.watchlist.service import add_item, list_items, remove_item, set_monitoring


def _now():
    return datetime.now(UTC)


async def _make_user(db_session, email="watchlist-svc-user@example.com"):
    user = User(email=email, password_hash=hash_password("a-long-enough-password"), created_at=_now())
    db_session.add(user)
    await db_session.flush()
    return user


def _eligible_lookup(symbol):
    return SymbolLookupResult(symbol=symbol, eligible=True, reason="eligible", asset_class="us_equity", tradable=True, source="alpaca")


def _ineligible_lookup(symbol):
    return SymbolLookupResult(symbol=symbol, eligible=False, reason="crypto assets are not eligible", asset_class="crypto", tradable=True, source="alpaca")


@pytest.mark.asyncio
async def test_add_item_succeeds_for_an_eligible_symbol(db_session, monkeypatch):
    user = await _make_user(db_session)

    async def fake_lookup(symbol):
        return _eligible_lookup(symbol)

    monkeypatch.setattr("app.watchlist.service.resolve_and_check_symbol", fake_lookup)

    result = await add_item(db_session, user_id=user.id, symbol="AAPL")

    assert result.ok is True
    assert result.item.symbol == "AAPL"
    assert result.item.continuous_monitoring_enabled is True


@pytest.mark.asyncio
async def test_add_item_fails_closed_for_an_ineligible_symbol(db_session, monkeypatch):
    user = await _make_user(db_session)

    async def fake_lookup(symbol):
        return _ineligible_lookup(symbol)

    monkeypatch.setattr("app.watchlist.service.resolve_and_check_symbol", fake_lookup)

    result = await add_item(db_session, user_id=user.id, symbol="BTCUSD")

    assert result.ok is False
    assert result.reason == "crypto assets are not eligible"


@pytest.mark.asyncio
async def test_add_item_rejects_a_duplicate_symbol_for_the_same_user(db_session, monkeypatch):
    user = await _make_user(db_session)

    async def fake_lookup(symbol):
        return _eligible_lookup(symbol)

    monkeypatch.setattr("app.watchlist.service.resolve_and_check_symbol", fake_lookup)
    await add_item(db_session, user_id=user.id, symbol="AAPL")

    result = await add_item(db_session, user_id=user.id, symbol="AAPL")

    assert result.ok is False
    assert result.reason == "already on watchlist"


@pytest.mark.asyncio
async def test_remove_item_succeeds_when_present(db_session, monkeypatch):
    user = await _make_user(db_session)

    async def fake_lookup(symbol):
        return _eligible_lookup(symbol)

    monkeypatch.setattr("app.watchlist.service.resolve_and_check_symbol", fake_lookup)
    await add_item(db_session, user_id=user.id, symbol="AAPL")

    result = await remove_item(db_session, user_id=user.id, symbol="AAPL")

    assert result.ok is True
    assert await list_items(db_session, user_id=user.id) == []


@pytest.mark.asyncio
async def test_remove_item_reports_not_found_when_absent(db_session):
    user = await _make_user(db_session)

    result = await remove_item(db_session, user_id=user.id, symbol="AAPL")

    assert result.ok is False
    assert result.reason == "not found"


@pytest.mark.asyncio
async def test_list_items_only_returns_the_given_users_rows(db_session, monkeypatch):
    user_a = await _make_user(db_session, email="watchlist-svc-a@example.com")
    user_b = await _make_user(db_session, email="watchlist-svc-b@example.com")

    async def fake_lookup(symbol):
        return _eligible_lookup(symbol)

    monkeypatch.setattr("app.watchlist.service.resolve_and_check_symbol", fake_lookup)
    await add_item(db_session, user_id=user_a.id, symbol="AAPL")
    await add_item(db_session, user_id=user_b.id, symbol="TSLA")

    items = await list_items(db_session, user_id=user_a.id)

    assert [i.symbol for i in items] == ["AAPL"]


@pytest.mark.asyncio
async def test_set_monitoring_toggles_the_flag(db_session, monkeypatch):
    user = await _make_user(db_session)

    async def fake_lookup(symbol):
        return _eligible_lookup(symbol)

    monkeypatch.setattr("app.watchlist.service.resolve_and_check_symbol", fake_lookup)
    await add_item(db_session, user_id=user.id, symbol="AAPL")

    result = await set_monitoring(db_session, user_id=user.id, symbol="AAPL", enabled=False)

    assert result.ok is True
    assert result.item.continuous_monitoring_enabled is False


@pytest.mark.asyncio
async def test_set_monitoring_reports_not_found_when_absent(db_session):
    user = await _make_user(db_session)

    result = await set_monitoring(db_session, user_id=user.id, symbol="AAPL", enabled=False)

    assert result.ok is False
    assert result.reason == "not found"
