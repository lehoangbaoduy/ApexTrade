from datetime import UTC, datetime

import pytest

from app.auth.models import User
from app.auth.security import hash_password


async def _make_user_and_login(client, db_session, email="config-user@example.com"):
    user = User(email=email, password_hash=hash_password("a-long-enough-password"), created_at=datetime.now(UTC))
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    login = await client.post("/api/auth/login", json={"email": email, "password": "a-long-enough-password"})
    return user, login.json()["access_token"]


@pytest.mark.asyncio
async def test_get_config_requires_auth(client, db_session):
    response = await client.get("/api/config")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_config_returns_locked_flags(client, db_session):
    _, token = await _make_user_and_login(client, db_session)

    response = await client.get("/api/config", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["paper_trading_only"] is True
    assert body["risk_approval_required"] is True


@pytest.mark.asyncio
async def test_put_config_cannot_unlock_paper_trading_only(client, db_session):
    """The update schema doesn't even accept these fields — server-side lock,
    not just a UI affordance (PRD §26.12)."""
    _, token = await _make_user_and_login(client, db_session)

    response = await client.put(
        "/api/config",
        json={"paper_trading_only": False, "risk_approval_required": False},
        headers={"Authorization": f"Bearer {token}"},
    )

    # Unknown/forbidden fields are rejected outright rather than silently
    # accepted-and-ignored, so a caller gets a clear signal, not false
    # confidence that the lock was toggled.
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_put_config_updates_scheduler_interval(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}

    response = await client.put(
        "/api/config",
        json={"scheduler_lightweight_monitor_interval_minutes": 10},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["scheduler_policy"]["lightweight_monitor_interval_minutes"] == 10


@pytest.mark.asyncio
async def test_focus_symbol_is_per_user_not_shared(client, db_session):
    """FR-5002: a user's focus symbol must not change another user's."""
    user_a, token_a = await _make_user_and_login(client, db_session, email="a@example.com")
    user_b, token_b = await _make_user_and_login(client, db_session, email="b@example.com")

    await client.put("/api/me/preferences", json={"focus_symbol": "NVDA"}, headers={"Authorization": f"Bearer {token_a}"})
    await client.put("/api/me/preferences", json={"focus_symbol": "MSFT"}, headers={"Authorization": f"Bearer {token_b}"})

    prefs_a = await client.get("/api/me/preferences", headers={"Authorization": f"Bearer {token_a}"})
    prefs_b = await client.get("/api/me/preferences", headers={"Authorization": f"Bearer {token_b}"})

    assert prefs_a.json()["focus_symbol"] == "NVDA"
    assert prefs_b.json()["focus_symbol"] == "MSFT"
