"""Watchlist REST endpoints — Engineering Handoff §6.2. Spec: APEXTR-INFRA-013."""
from datetime import UTC, datetime

import pytest

from app.auth.models import User
from app.auth.security import hash_password
from app.market.service import SymbolLookupResult


async def _make_user_and_login(client, db_session, email="watchlist-router-user@example.com"):
    user = User(email=email, password_hash=hash_password("a-long-enough-password"), created_at=datetime.now(UTC))
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    login = await client.post("/api/auth/login", json={"email": email, "password": "a-long-enough-password"})
    return user, login.json()["access_token"]


def _patch_eligible(monkeypatch):
    async def fake_lookup(symbol):
        return SymbolLookupResult(symbol=symbol, eligible=True, reason="eligible", asset_class="us_equity", tradable=True, source="alpaca")

    monkeypatch.setattr("app.watchlist.service.resolve_and_check_symbol", fake_lookup)


def _patch_ineligible(monkeypatch, reason="crypto assets are not eligible"):
    async def fake_lookup(symbol):
        return SymbolLookupResult(symbol=symbol, eligible=False, reason=reason, asset_class="crypto", tradable=True, source="alpaca")

    monkeypatch.setattr("app.watchlist.service.resolve_and_check_symbol", fake_lookup)


def _patch_unavailable(monkeypatch):
    async def fake_lookup(symbol):
        return SymbolLookupResult(
            symbol=symbol, eligible=False, reason="asset lookup provider unavailable",
            asset_class=None, tradable=None, source="unavailable",
        )

    monkeypatch.setattr("app.watchlist.service.resolve_and_check_symbol", fake_lookup)


@pytest.mark.asyncio
async def test_list_watchlist_requires_auth(client, db_session):
    response = await client.get("/api/me/watchlist")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_list_watchlist_returns_only_the_current_users_items(client, db_session, monkeypatch):
    _patch_eligible(monkeypatch)
    _, token_a = await _make_user_and_login(client, db_session, email="watchlist-router-a@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    await client.post("/api/me/watchlist/items", json={"symbol": "AAPL"}, headers=headers_a)

    _, token_b = await _make_user_and_login(client, db_session, email="watchlist-router-b@example.com")
    headers_b = {"Authorization": f"Bearer {token_b}"}
    await client.post("/api/me/watchlist/items", json={"symbol": "TSLA"}, headers=headers_b)

    response = await client.get("/api/me/watchlist", headers=headers_a)

    assert response.status_code == 200
    symbols = [item["symbol"] for item in response.json()["items"]]
    assert symbols == ["AAPL"]


@pytest.mark.asyncio
async def test_add_watchlist_item_requires_auth(client, db_session):
    response = await client.post("/api/me/watchlist/items", json={"symbol": "AAPL"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_add_watchlist_item_returns_201_for_an_eligible_symbol(client, db_session, monkeypatch):
    _patch_eligible(monkeypatch)
    _, token = await _make_user_and_login(client, db_session)

    response = await client.post(
        "/api/me/watchlist/items", json={"symbol": "AAPL"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["symbol"] == "AAPL"
    assert body["continuous_monitoring_enabled"] is True


@pytest.mark.asyncio
async def test_add_watchlist_item_rejects_a_malformed_symbol(client, db_session):
    _, token = await _make_user_and_login(client, db_session)

    response = await client.post(
        "/api/me/watchlist/items", json={"symbol": "not a symbol!"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_add_watchlist_item_rejects_an_ineligible_symbol(client, db_session, monkeypatch):
    _patch_ineligible(monkeypatch)
    _, token = await _make_user_and_login(client, db_session)

    response = await client.post(
        "/api/me/watchlist/items", json={"symbol": "BTCUSD"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 422
    assert "crypto" in response.json()["detail"]


@pytest.mark.asyncio
async def test_add_watchlist_item_returns_503_when_the_lookup_provider_is_unavailable(client, db_session, monkeypatch):
    _patch_unavailable(monkeypatch)
    _, token = await _make_user_and_login(client, db_session)

    response = await client.post(
        "/api/me/watchlist/items", json={"symbol": "AAPL"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 503


@pytest.mark.asyncio
async def test_add_watchlist_item_returns_409_for_a_duplicate(client, db_session, monkeypatch):
    _patch_eligible(monkeypatch)
    _, token = await _make_user_and_login(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}
    await client.post("/api/me/watchlist/items", json={"symbol": "AAPL"}, headers=headers)

    response = await client.post("/api/me/watchlist/items", json={"symbol": "AAPL"}, headers=headers)

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_remove_watchlist_item_requires_auth(client, db_session):
    response = await client.delete("/api/me/watchlist/items/AAPL")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_remove_watchlist_item_returns_204_when_present(client, db_session, monkeypatch):
    _patch_eligible(monkeypatch)
    _, token = await _make_user_and_login(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}
    await client.post("/api/me/watchlist/items", json={"symbol": "AAPL"}, headers=headers)

    response = await client.delete("/api/me/watchlist/items/AAPL", headers=headers)

    assert response.status_code == 204


@pytest.mark.asyncio
async def test_remove_watchlist_item_returns_404_when_absent(client, db_session):
    _, token = await _make_user_and_login(client, db_session)

    response = await client.delete("/api/me/watchlist/items/AAPL", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_set_monitoring_requires_auth(client, db_session):
    response = await client.put("/api/me/watchlist/items/AAPL/monitoring", json={"enabled": False})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_set_monitoring_returns_200_and_toggles_the_flag(client, db_session, monkeypatch):
    _patch_eligible(monkeypatch)
    _, token = await _make_user_and_login(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}
    await client.post("/api/me/watchlist/items", json={"symbol": "AAPL"}, headers=headers)

    response = await client.put("/api/me/watchlist/items/AAPL/monitoring", json={"enabled": False}, headers=headers)

    assert response.status_code == 200
    assert response.json()["continuous_monitoring_enabled"] is False


@pytest.mark.asyncio
async def test_set_monitoring_returns_404_when_absent(client, db_session):
    _, token = await _make_user_and_login(client, db_session)

    response = await client.put(
        "/api/me/watchlist/items/AAPL/monitoring", json={"enabled": False}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 404
