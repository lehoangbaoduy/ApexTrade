from datetime import UTC, datetime

import pytest

from app.auth.models import User
from app.auth.security import hash_password


async def _make_user_and_login(client, db_session, email="budget-user@example.com"):
    user = User(email=email, password_hash=hash_password("a-long-enough-password"), created_at=datetime.now(UTC))
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    login = await client.post("/api/auth/login", json={"email": email, "password": "a-long-enough-password"})
    return user, login.json()["access_token"]


@pytest.mark.asyncio
async def test_get_budget_status_requires_auth(client, db_session):
    response = await client.get("/api/budget/status")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_budget_status_returns_real_zero_state_by_default(client, db_session):
    # No Anthropic calls happen anywhere yet in Phase 0 — this must show the
    # real $0.00/$10.00 state, never a fabricated non-zero number (NFR-0001).
    _, token = await _make_user_and_login(client, db_session)

    response = await client.get("/api/budget/status", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert float(body["spent_usd"]) == 0.0
    assert float(body["cap_usd"]) == 10.00
    assert float(body["remaining_usd"]) == 10.00
    assert body["exhausted"] is False
