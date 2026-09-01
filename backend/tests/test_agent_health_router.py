"""GET /api/agents/health — Spec: APEXTR-API-001."""
from datetime import UTC, datetime

import pytest

from app.auth.models import User
from app.auth.security import hash_password


async def _make_user_and_login(client, db_session, email="agent-health-user@example.com"):
    user = User(email=email, password_hash=hash_password("a-long-enough-password"), created_at=datetime.now(UTC))
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    login = await client.post("/api/auth/login", json={"email": email, "password": "a-long-enough-password"})
    return user, login.json()["access_token"]


@pytest.mark.asyncio
async def test_agent_health_requires_auth(client, db_session):
    response = await client.get("/api/agents/health")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_agent_health_returns_not_connected_for_every_known_agent_by_default(client, db_session):
    _, token = await _make_user_and_login(client, db_session)

    response = await client.get("/api/agents/health", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["agents"]["news"]["status"] == "NOT_CONNECTED"
    assert body["agents"]["tech"]["status"] == "NOT_CONNECTED"
    assert body["agents"]["macro"]["status"] == "NOT_CONNECTED"
    assert body["agents"]["flow"]["status"] == "NOT_CONNECTED"
    assert body["agents"]["analyst_dir"]["status"] == "NOT_CONNECTED"


@pytest.mark.asyncio
async def test_agent_health_covers_the_research_division_too(client, db_session):
    # APEXTR-INFRA-036: Research's agents must surface real status through
    # this same generic mechanism, not just Analyst's -- an agent that has
    # genuinely never run still honestly shows NOT_CONNECTED here.
    _, token = await _make_user_and_login(client, db_session)

    response = await client.get("/api/agents/health", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["agents"]["bull_researcher"]["status"] == "NOT_CONNECTED"
    assert body["agents"]["bear_researcher"]["status"] == "NOT_CONNECTED"
    assert body["agents"]["research_dir"]["status"] == "NOT_CONNECTED"


@pytest.mark.asyncio
async def test_agent_health_covers_the_risk_division_too(client, db_session):
    # APEXTR-INFRA-042: the 5 Risk specialists, risk_dir, and the
    # deterministic compliance check must surface real status through this
    # same generic mechanism -- omitted since Phase 3 M2/M3 added them.
    _, token = await _make_user_and_login(client, db_session)

    response = await client.get("/api/agents/health", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["agents"]["pos_risk"]["status"] == "NOT_CONNECTED"
    assert body["agents"]["event_risk"]["status"] == "NOT_CONNECTED"
    assert body["agents"]["port_risk"]["status"] == "NOT_CONNECTED"
    assert body["agents"]["opts_risk"]["status"] == "NOT_CONNECTED"
    assert body["agents"]["corr_shield_ag"]["status"] == "NOT_CONNECTED"
    assert body["agents"]["risk_dir"]["status"] == "NOT_CONNECTED"
    assert body["agents"]["compliance"]["status"] == "NOT_CONNECTED"
