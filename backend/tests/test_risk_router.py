"""Risk REST endpoints — Engineering Handoff §6.8. Spec: APEXTR-INFRA-043."""
import uuid
from datetime import UTC, datetime

import pytest

from app.auth.models import User
from app.auth.security import hash_password
from app.pipeline.models import AgentRun
from app.pipeline.service import create_run
from app.risk import circuit_breaker
from app.risk.compliance import COMPLIANCE_AGENT_ID
from app.risk.models import RiskEnvelope


async def _make_user_and_login(client, db_session, email="risk-router-user@example.com"):
    user = User(email=email, password_hash=hash_password("a-long-enough-password"), created_at=datetime.now(UTC))
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    login = await client.post("/api/auth/login", json={"email": email, "password": "a-long-enough-password"})
    return user, login.json()["access_token"]


def _make_envelope(run_id, symbol="NVDA", status="APPROVE"):
    now = datetime.now(UTC)
    return RiskEnvelope(
        id=uuid.uuid4(), run_id=run_id, symbol=symbol, status=status,
        max_position_pct_nav=5.0, max_loss_pct_nav=2.0, max_contracts=None,
        allowed_strategy_classes=["long_equity"], prohibited_actions=[],
        required_exit_conditions=["stop at -2% NAV"], risk_flags=["some flag"],
        dis_before=None, dis_min_after=None, var_before_pct_nav=None, var_max_after_pct_nav=None,
        created_at=now, updated_at=now,
    )


def _make_compliance_run(run_id, passed=True, rules=None):
    now = datetime.now(UTC)
    return AgentRun(
        id=uuid.uuid4(), run_id=run_id, agent_id=COMPLIANCE_AGENT_ID, status="COMPLETED",
        output={"passed": passed, "rules": rules or []}, created_at=now, updated_at=now,
    )


# --- GET /api/risk/snapshot --------------------------------------------------

@pytest.mark.asyncio
async def test_get_snapshot_requires_auth(client, db_session):
    response = await client.get("/api/risk/snapshot", params={"symbol": "NVDA"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_snapshot_rejects_malformed_symbol(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    response = await client.get(
        "/api/risk/snapshot", params={"symbol": "not a symbol!!"}, headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_snapshot_returns_real_policy_and_active_breaker_with_no_data_yet(client, db_session):
    _, token = await _make_user_and_login(client, db_session)

    response = await client.get(
        "/api/risk/snapshot", params={"symbol": "NVDA"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["symbol"] == "NVDA"
    assert "max_position_pct_nav" in body["risk_policy"]
    assert body["circuit_breaker"]["status"] == "ACTIVE"
    assert body["latest_envelope"] is None
    assert body["latest_compliance"] is None


@pytest.mark.asyncio
async def test_get_snapshot_returns_latest_envelope_and_compliance_for_the_symbol(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    run = await create_run(db_session, symbol="NVDA", source="on_demand")
    db_session.add(_make_envelope(run.id, symbol="NVDA", status="APPROVE_WITH_CONDITIONS"))
    db_session.add(_make_compliance_run(run.id, passed=True, rules=[{"rule": "paper_trading_only", "passed": True}]))
    await db_session.commit()

    response = await client.get(
        "/api/risk/snapshot", params={"symbol": "NVDA"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["latest_envelope"]["status"] == "APPROVE_WITH_CONDITIONS"
    assert body["latest_envelope"]["symbol"] == "NVDA"
    assert body["latest_envelope"]["dis_before"] is None
    assert body["latest_compliance"]["passed"] is True
    assert body["latest_compliance"]["rules"] == [{"rule": "paper_trading_only", "passed": True}]


# --- GET /api/risk/circuit-breaker -------------------------------------------

@pytest.mark.asyncio
async def test_get_circuit_breaker_requires_auth(client, db_session):
    response = await client.get("/api/risk/circuit-breaker")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_circuit_breaker_returns_active_with_no_events_by_default(client, db_session):
    _, token = await _make_user_and_login(client, db_session)

    response = await client.get("/api/risk/circuit-breaker", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ACTIVE"
    assert body["events"] == []


@pytest.mark.asyncio
async def test_get_circuit_breaker_returns_halted_with_event_history_after_a_trigger(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    run = await create_run(db_session, symbol="NVDA", source="on_demand")
    await circuit_breaker.trigger(db_session, reason="compliance_failed:paper_trading_only", run_id=run.id)

    response = await client.get("/api/risk/circuit-breaker", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "HALTED"
    assert body["reason"] == "compliance_failed:paper_trading_only"
    assert len(body["events"]) == 1
    assert body["events"][0]["event_type"] == "TRIGGERED"


# --- POST /api/risk/circuit-breaker/clear ------------------------------------

@pytest.mark.asyncio
async def test_clear_circuit_breaker_requires_auth(client, db_session):
    response = await client.post("/api/risk/circuit-breaker/clear", json={"reason": "resolved"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_clear_circuit_breaker_rejects_empty_reason(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    response = await client.post(
        "/api/risk/circuit-breaker/clear", json={"reason": ""}, headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_clear_circuit_breaker_returns_409_when_not_currently_halted(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    response = await client.post(
        "/api/risk/circuit-breaker/clear", json={"reason": "nothing to clear"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_clear_circuit_breaker_clears_a_real_halt_and_records_the_clearing_user(client, db_session):
    user, token = await _make_user_and_login(client, db_session)
    run = await create_run(db_session, symbol="NVDA", source="on_demand")
    await circuit_breaker.trigger(db_session, reason="compliance_failed:paper_trading_only", run_id=run.id)

    response = await client.post(
        "/api/risk/circuit-breaker/clear", json={"reason": "manually verified, resuming"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ACTIVE"

    history = await client.get("/api/risk/circuit-breaker", headers={"Authorization": f"Bearer {token}"})
    events = history.json()["events"]
    assert events[0]["event_type"] == "CLEARED"
    assert events[0]["cleared_by_user_id"] == str(user.id)


# --- GET /api/risk/dis, /api/risk/var -----------------------------------------

@pytest.mark.asyncio
async def test_get_dis_requires_auth(client, db_session):
    response = await client.get("/api/risk/dis")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_dis_returns_real_honest_no_positions_score_for_an_empty_book(client, db_session):
    # No ledger/positions set up -- real endpoint, real empty-book answer
    # (dis=100.0, "no concentration risk" because there is nothing to
    # concentrate), not the old static "unavailable" placeholder.
    _, token = await _make_user_and_login(client, db_session)
    response = await client.get("/api/risk/dis", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "NO_POSITIONS"
    assert body["dis"] == 100.0
    assert body["reason"] is None


@pytest.mark.asyncio
async def test_get_var_returns_real_honest_no_positions_score_for_an_empty_book(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    response = await client.get("/api/risk/var", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "NO_POSITIONS"
    assert body["var_pct_nav"] == 0.0
    assert body["reason"] is None


# --- POST /api/reports/risk ---------------------------------------------------

@pytest.mark.asyncio
async def test_post_risk_report_requires_auth(client, db_session):
    response = await client.post("/api/reports/risk", json={"symbol": "NVDA"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_post_risk_report_rejects_malformed_symbol(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    response = await client.post(
        "/api/reports/risk", json={"symbol": "not a symbol!!"}, headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_post_risk_report_assembles_real_data_for_the_symbol(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    run = await create_run(db_session, symbol="NVDA", source="on_demand")
    db_session.add(_make_envelope(run.id, symbol="NVDA", status="VETO"))
    db_session.add(_make_compliance_run(run.id, passed=False, rules=[{"rule": "paper_trading_only", "passed": False}]))
    await db_session.commit()
    await circuit_breaker.trigger(db_session, reason="compliance_failed:paper_trading_only", run_id=run.id)

    response = await client.post(
        "/api/reports/risk", json={"symbol": "NVDA"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["symbol"] == "NVDA"
    assert "max_position_pct_nav" in body["risk_policy"]
    assert body["circuit_breaker"]["status"] == "HALTED"
    assert len(body["circuit_breaker"]["events"]) == 1
    assert body["latest_envelope"]["status"] == "VETO"
    assert body["latest_compliance"]["passed"] is False
