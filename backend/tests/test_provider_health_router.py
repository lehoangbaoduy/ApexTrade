from datetime import UTC, datetime

import pytest

from app.auth.models import User
from app.auth.security import hash_password
from app.market.service import record_probe_result


async def _make_user_and_login(client, db_session, email="provider-health-user@example.com"):
    user = User(email=email, password_hash=hash_password("a-long-enough-password"), created_at=datetime.now(UTC))
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    login = await client.post("/api/auth/login", json={"email": email, "password": "a-long-enough-password"})
    return user, login.json()["access_token"]


@pytest.mark.asyncio
async def test_get_provider_health_requires_auth(client, db_session):
    response = await client.get("/api/providers/health")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_provider_never_probed_shows_unavailable_not_fabricated_healthy(client, db_session):
    _, token = await _make_user_and_login(client, db_session)

    response = await client.get("/api/providers/health", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    providers = {p["provider_name"]: p for p in response.json()["providers"]}
    assert providers["fred"]["status"] == "UNAVAILABLE"


@pytest.mark.asyncio
async def test_probed_provider_reflects_real_recorded_status(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    await record_probe_result(db_session, provider_name="fred", success=True)
    await record_probe_result(db_session, provider_name="fred", success=True)
    await record_probe_result(db_session, provider_name="fred", success=True)

    response = await client.get("/api/providers/health", headers={"Authorization": f"Bearer {token}"})

    providers = {p["provider_name"]: p for p in response.json()["providers"]}
    assert providers["fred"]["status"] == "HEALTHY"


@pytest.mark.asyncio
async def test_not_yet_implemented_providers_show_honest_state_not_healthy(client, db_session):
    """News/options/Anthropic-Director providers have no adapter yet in
    Phase 0 — they must show an honest 'not implemented' state rather than a
    fabricated healthy/degraded status (NFR-0001)."""
    _, token = await _make_user_and_login(client, db_session)

    response = await client.get("/api/providers/health", headers={"Authorization": f"Bearer {token}"})

    providers = {p["provider_name"]: p for p in response.json()["providers"]}
    assert providers["news"]["status"] == "NOT_IMPLEMENTED"
