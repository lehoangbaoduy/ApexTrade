"""Pipeline REST endpoints — Engineering Handoff §6.5. Spec: APEXTR-INFRA-011."""
import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from app.auth.models import User
from app.auth.security import hash_password
from app.cost.models import LlmSpend
from app.market.providers.alpaca import BarsResult
from app.pipeline.models import CioRecommendation
from app.pipeline.ondemand_gate import ON_DEMAND_RATE_LIMIT_PER_HOUR


@pytest.fixture(autouse=True)
def _mock_market_data_healthy(monkeypatch):
    # APEXTR-INFRA-025's on-demand gate makes a live get_bars call before
    # every manual create-run request. Every test in this file that isn't
    # specifically exercising that gate's data-freshness leg shouldn't have
    # to know that — default to "healthy" and let the few tests that care
    # override it with their own monkeypatch.
    async def fake_get_bars(symbol, timeframe="1Day", limit=1):
        return BarsResult(True, [{"t": "2026-01-01T00:00:00Z", "o": 1, "h": 1, "l": 1, "c": 1, "v": 1}])

    monkeypatch.setattr("app.pipeline.ondemand_gate.get_bars", fake_get_bars)


async def _make_user_and_login(client, db_session, email="pipeline-router-user@example.com"):
    user = User(email=email, password_hash=hash_password("a-long-enough-password"), created_at=datetime.now(UTC))
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    login = await client.post("/api/auth/login", json={"email": email, "password": "a-long-enough-password"})
    return user, login.json()["access_token"]


@pytest.mark.asyncio
async def test_create_run_requires_auth(client, db_session):
    response = await client.post("/api/pipeline/runs", json={"symbol": "AAPL"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_run_returns_201_with_five_honest_stages(client, db_session):
    _, token = await _make_user_and_login(client, db_session)

    response = await client.post(
        "/api/pipeline/runs", json={"symbol": "AAPL"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["symbol"] == "AAPL"
    assert body["source"] == "manual"
    assert body["status"] == "QUEUED"
    assert body["market_snapshot_id"] is None
    stages_by_name = {s["stage"]: s["status"] for s in body["stages"]}
    assert stages_by_name["ANALYSIS"] == "QUEUED"
    assert stages_by_name["RESEARCH_DEBATE"] == "QUEUED"
    assert stages_by_name["RISK_APPROVAL"] == "QUEUED"
    assert stages_by_name["CIO_REVIEW"] == "QUEUED"
    assert stages_by_name["TRADE_CONSTRUCTION"] == "NOT_IMPLEMENTED"


@pytest.mark.asyncio
async def test_create_run_rejects_a_malformed_symbol(client, db_session):
    _, token = await _make_user_and_login(client, db_session)

    response = await client.post(
        "/api/pipeline/runs", json={"symbol": "not a symbol!"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_run_ignores_a_client_supplied_source(client, db_session):
    _, token = await _make_user_and_login(client, db_session)

    response = await client.post(
        "/api/pipeline/runs", json={"symbol": "AAPL", "source": "scheduled"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 201
    assert response.json()["source"] == "manual"


@pytest.mark.asyncio
async def test_get_run_requires_auth(client, db_session):
    response = await client.get(f"/api/pipeline/runs/{uuid.uuid4()}")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_run_returns_404_for_unknown_run(client, db_session):
    _, token = await _make_user_and_login(client, db_session)

    response = await client.get(f"/api/pipeline/runs/{uuid.uuid4()}", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_run_returns_the_created_run(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}
    created = (await client.post("/api/pipeline/runs", json={"symbol": "AAPL"}, headers=headers)).json()

    response = await client.get(f"/api/pipeline/runs/{created['id']}", headers=headers)

    assert response.status_code == 200
    assert response.json()["id"] == created["id"]


@pytest.mark.asyncio
async def test_cancel_run_returns_404_for_unknown_run(client, db_session):
    _, token = await _make_user_and_login(client, db_session)

    response = await client.post(
        f"/api/pipeline/runs/{uuid.uuid4()}/cancel", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_cancel_run_succeeds_and_reports_canceled_status(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}
    created = (await client.post("/api/pipeline/runs", json={"symbol": "AAPL"}, headers=headers)).json()

    response = await client.post(f"/api/pipeline/runs/{created['id']}/cancel", headers=headers)

    assert response.status_code == 200
    assert response.json()["status"] == "CANCELED"


@pytest.mark.asyncio
async def test_cancel_run_returns_409_for_an_already_terminal_run(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}
    created = (await client.post("/api/pipeline/runs", json={"symbol": "AAPL"}, headers=headers)).json()
    await client.post(f"/api/pipeline/runs/{created['id']}/cancel", headers=headers)

    response = await client.post(f"/api/pipeline/runs/{created['id']}/cancel", headers=headers)

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_list_runs_filters_by_symbol(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}
    await client.post("/api/pipeline/runs", json={"symbol": "AAPL"}, headers=headers)
    await client.post("/api/pipeline/runs", json={"symbol": "TSLA"}, headers=headers)

    response = await client.get("/api/pipeline/runs", params={"symbol": "AAPL"}, headers=headers)

    assert response.status_code == 200
    runs = response.json()["runs"]
    assert len(runs) == 1
    assert runs[0]["symbol"] == "AAPL"


@pytest.mark.asyncio
async def test_list_runs_requires_auth(client, db_session):
    response = await client.get("/api/pipeline/runs")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_list_runs_filter_is_case_insensitive(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}
    await client.post("/api/pipeline/runs", json={"symbol": "AAPL"}, headers=headers)

    response = await client.get("/api/pipeline/runs", params={"symbol": "aapl"}, headers=headers)

    assert response.status_code == 200
    runs = response.json()["runs"]
    assert len(runs) == 1
    assert runs[0]["symbol"] == "AAPL"


@pytest.mark.asyncio
async def test_create_run_joins_an_existing_fresh_run_for_the_same_symbol(client, db_session):
    # PRD §15.4 coalescing, exercised through the real REST route: a second
    # on-demand request for the same symbol within the coalescing window
    # must not spawn a second Claude-charging run.
    _, token = await _make_user_and_login(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}

    first = await client.post("/api/pipeline/runs", json={"symbol": "AAPL"}, headers=headers)
    second = await client.post("/api/pipeline/runs", json={"symbol": "AAPL"}, headers=headers)

    assert first.status_code == 201
    assert second.status_code == 201
    second_body = second.json()
    assert second_body["status"] == "JOINED"
    assert second_body["joined_run_id"] == first.json()["id"]
    assert second_body["stages"] == []


@pytest.mark.asyncio
async def test_create_run_rejects_over_the_on_demand_rate_limit(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}
    # Distinct symbols so coalescing (§15.4) never intercepts these before
    # the rate limit (§15.7) has a chance to — each is a genuinely new run.
    symbols = ["AAAA", "BBBB", "CCCC", "DDDD", "EEEE", "FFFF", "GGGG", "HHHH", "IIII", "JJJJ"]
    assert len(symbols) == ON_DEMAND_RATE_LIMIT_PER_HOUR
    for symbol in symbols:
        response = await client.post("/api/pipeline/runs", json={"symbol": symbol}, headers=headers)
        assert response.status_code == 201

    response = await client.post("/api/pipeline/runs", json={"symbol": "KKKKKK"}, headers=headers)

    assert response.status_code == 429


@pytest.mark.asyncio
async def test_create_run_rejects_when_the_monthly_budget_is_exhausted(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    now = datetime.now(UTC)
    db_session.add(LlmSpend(
        id=uuid.uuid4(), purpose="director_synthesis", model="claude-sonnet-5", status="completed",
        estimated_cost_usd=Decimal("10.00"), actual_cost_usd=Decimal("10.00"),
        tokens_in=1000, tokens_out=1000, created_at=now, updated_at=now,
    ))
    await db_session.commit()

    response = await client.post(
        "/api/pipeline/runs", json={"symbol": "AAPL"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 503


@pytest.mark.asyncio
async def test_get_run_response_has_null_cio_recommendation_when_none_exists(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}
    created = (await client.post("/api/pipeline/runs", json={"symbol": "AAPL"}, headers=headers)).json()

    response = await client.get(f"/api/pipeline/runs/{created['id']}", headers=headers)

    assert response.status_code == 200
    assert response.json()["cio_recommendation"] is None


@pytest.mark.asyncio
async def test_get_run_response_includes_the_cio_recommendation_when_one_exists(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}
    created = (await client.post("/api/pipeline/runs", json={"symbol": "AAPL"}, headers=headers)).json()
    now = datetime.now(UTC)
    db_session.add(CioRecommendation(
        id=uuid.uuid4(), run_id=uuid.UUID(created["id"]), symbol="AAPL", decision="NO_TRADE",
        instrument=None, candidate=None, confidence=70, thesis="Analyst division leans bullish.",
        director_contributions=[{"director_id": "analyst_dir", "weight_pct": 100, "stance": "BULLISH", "confidence": 70}],
        supporting_evidence_ids=["ev-1"], contradicting_evidence_ids=[], risk_summary=None,
        invalidation_conditions=[], exit_triggers=[], market_snapshot_id=None, actionable=False,
        stage_coverage={"ANALYSIS": "COMPLETED", "CIO_REVIEW": "COMPLETED"},
        generated_at=now, valid_until=None, created_at=now, updated_at=now,
    ))
    await db_session.commit()

    response = await client.get(f"/api/pipeline/runs/{created['id']}", headers=headers)

    assert response.status_code == 200
    rec = response.json()["cio_recommendation"]
    assert rec is not None
    assert rec["decision"] == "NO_TRADE"
    assert rec["actionable"] is False
    assert rec["thesis"] == "Analyst division leans bullish."
    assert rec["confidence"] == 70


@pytest.mark.asyncio
async def test_get_run_response_has_empty_agent_runs_and_director_syntheses_by_default(client, db_session):
    _, token = await _make_user_and_login(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}
    created = (await client.post("/api/pipeline/runs", json={"symbol": "AAPL"}, headers=headers)).json()

    response = await client.get(f"/api/pipeline/runs/{created['id']}", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["agent_runs"] == []
    assert body["director_syntheses"] == []


@pytest.mark.asyncio
async def test_get_run_response_includes_real_agent_runs_and_director_syntheses(client, db_session):
    from app.pipeline.models import AgentRun, DirectorSynthesis

    _, token = await _make_user_and_login(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}
    created = (await client.post("/api/pipeline/runs", json={"symbol": "AAPL"}, headers=headers)).json()
    run_id = uuid.UUID(created["id"])
    now = datetime.now(UTC)

    db_session.add(AgentRun(
        id=uuid.uuid4(), run_id=run_id, agent_id="news", status="COMPLETED",
        output={"signal": "BULLISH"}, tokens_in=100, tokens_out=50, latency_ms=250.0,
        model="qwen2.5:7b", created_at=now, updated_at=now,
    ))
    db_session.add(DirectorSynthesis(
        id=uuid.uuid4(), run_id=run_id, director_id="analyst_dir", stance="NEUTRAL",
        confidence=60, agreement_pct=100, member_contributions=[{"agent_id": "news", "weight_pct": 100}],
        key_evidence_ids=["ev-1"], key_conflicts=[], summary="Neutral read.", created_at=now, updated_at=now,
    ))
    await db_session.commit()

    response = await client.get(f"/api/pipeline/runs/{created['id']}", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert len(body["agent_runs"]) == 1
    assert body["agent_runs"][0]["agent_id"] == "news"
    assert body["agent_runs"][0]["output"] == {"signal": "BULLISH"}
    assert len(body["director_syntheses"]) == 1
    assert body["director_syntheses"][0]["director_id"] == "analyst_dir"
    assert body["director_syntheses"][0]["summary"] == "Neutral read."
    assert body["director_syntheses"][0]["key_evidence_ids"] == ["ev-1"]


@pytest.mark.asyncio
async def test_create_run_rejects_when_market_data_is_unavailable(client, db_session, monkeypatch):
    async def fake_get_bars(symbol, timeframe="1Day", limit=1):
        return BarsResult(False, None, "Alpaca API credentials not configured")

    monkeypatch.setattr("app.pipeline.ondemand_gate.get_bars", fake_get_bars)
    _, token = await _make_user_and_login(client, db_session)

    response = await client.post(
        "/api/pipeline/runs", json={"symbol": "AAPL"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 503
