"""Risk Director — PRD §11.8/§12.3/§17. Spec: APEXTR-INFRA-039.

Structurally mirrors test_research_director.py's integration tests, with
three risk-specific paths research doesn't have: (1) the circuit breaker is
checked FIRST, before any specialist/Compliance work, and short-circuits to
a VETO envelope at zero LLM cost if already HALTED; (2) a Compliance FAIL
forces VETO unconditionally and trips the breaker, regardless of quorum/LLM
outcome; (3) an LLM-judged VETO (Compliance passed, the model itself chose
VETO) does NOT trip the breaker — only a genuine deterministic Compliance
breach halts the whole fund (PRD §17.7's "low CIO conviction is not a
circuit-breaker trigger", generalized).
"""
import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.agents.directors.research_director import DIRECTOR_ID as RESEARCH_DIRECTOR_ID
from app.agents.directors.risk_director import DIRECTOR_ID, run_risk_stage
from app.agents.providers.base import LLMResult
from app.pipeline.models import AgentRun, DirectorSynthesis, PipelineStage
from app.pipeline.service import create_run
from app.risk.circuit_breaker import BreakerStatus
from app.risk.models import RiskEnvelope


def _research_synthesis(run_id):
    now = datetime.now(UTC)
    return DirectorSynthesis(
        id=uuid.uuid4(), run_id=run_id, director_id=RESEARCH_DIRECTOR_ID,
        stance="BULLISH", confidence=65, agreement_pct=50, member_contributions=[],
        key_evidence_ids=["ev-1"], key_conflicts=[], summary="Research synthesis.",
        created_at=now, updated_at=now,
    )


def _completed_run(agent_id, rating="BULLISH", confidence=70):
    return AgentRun(
        id=uuid.uuid4(), run_id=uuid.uuid4(), agent_id=agent_id, status="COMPLETED",
        output={
            "agent_id": agent_id, "symbol": "NVDA", "run_id": "r", "signal": 0.0,
            "rating": rating, "confidence": confidence, "summary": "s",
            "evidence": [], "contradictions": [], "outputs": [],
        },
        created_at=datetime.now(UTC), updated_at=datetime.now(UTC),
    )


def _failed_run(agent_id):
    return AgentRun(
        id=uuid.uuid4(), run_id=uuid.uuid4(), agent_id=agent_id, status="FAILED",
        output={"error": "boom"}, created_at=datetime.now(UTC), updated_at=datetime.now(UTC),
    )


def _patch_risk_division(monkeypatch, agent_runs):
    async def fake_run_risk_division(session, run_id, symbol):
        return agent_runs

    monkeypatch.setattr("app.agents.directors.risk_director.run_risk_division", fake_run_risk_division)


def _patch_compliance(monkeypatch, passed, rules=None):
    from app.risk.compliance import ComplianceResult

    async def fake_run_compliance_check(session, run_id, symbol, breaker_status, quorum):
        result = ComplianceResult(passed=passed, rules=rules or [{"rule": "x", "passed": passed, "detail": None}])
        agent_run = AgentRun(
            id=uuid.uuid4(), run_id=run_id, agent_id="compliance",
            status="COMPLETED", output={"passed": passed, "rules": result.rules},
            created_at=datetime.now(UTC), updated_at=datetime.now(UTC),
        )
        return result, agent_run

    monkeypatch.setattr("app.agents.directors.risk_director.run_compliance_check", fake_run_compliance_check)


def _patch_breaker_status(monkeypatch, status="ACTIVE", reason=None):
    async def fake_get_breaker_status(session):
        return BreakerStatus(status=status, reason=reason, since=None)

    monkeypatch.setattr("app.agents.directors.risk_director.get_breaker_status", fake_get_breaker_status)


def _patch_trigger_breaker(monkeypatch):
    calls = []

    async def fake_trigger(session, reason, run_id):
        calls.append({"reason": reason, "run_id": run_id})

    monkeypatch.setattr("app.agents.directors.risk_director.trigger_breaker", fake_trigger)
    return calls


def _patch_director_llm(monkeypatch, guarded_ok, structured_output=None, reason=None):
    from app.agents.providers.budget_guard import GuardedGenerateResult

    async def fake_call_with_budget_guard(session, provider, **kwargs):
        if not guarded_ok:
            return GuardedGenerateResult(ok=False, result=None, reason=reason)
        return GuardedGenerateResult(
            ok=True,
            result=LLMResult(
                structured_output=structured_output, tokens_in=100, tokens_out=50, cache_tokens=0,
                latency_ms=200.0, estimated_cost_usd=Decimal("0"), provider_request_id="msg_1", model="claude-sonnet-5",
            ),
            reason=None,
        )

    monkeypatch.setattr("app.agents.directors.risk_director.call_with_budget_guard", fake_call_with_budget_guard)


@pytest.mark.asyncio
async def test_run_risk_stage_fails_with_no_llm_call_when_research_synthesis_is_missing(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")

    async def fail_if_called(session, provider, **kwargs):
        raise AssertionError("Risk Director LLM must not be called with no Research synthesis to evaluate")

    monkeypatch.setattr("app.agents.directors.risk_director.call_with_budget_guard", fail_if_called)

    result = await run_risk_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    assert "research" in result.failure_reason.lower()

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "RISK_APPROVAL")
    )).scalar_one()
    assert stage.status == "FAILED"


@pytest.mark.asyncio
async def test_run_risk_stage_short_circuits_to_veto_when_breaker_already_halted(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    db_session.add(_research_synthesis(run.id))
    await db_session.commit()
    _patch_breaker_status(monkeypatch, status="HALTED", reason="prior Compliance breach")

    async def fail_if_called(*args, **kwargs):
        raise AssertionError("must not run specialists/Compliance/LLM while already HALTED")

    monkeypatch.setattr("app.agents.directors.risk_director.run_risk_division", fail_if_called)
    monkeypatch.setattr("app.agents.directors.risk_director.run_compliance_check", fail_if_called)
    monkeypatch.setattr("app.agents.directors.risk_director.call_with_budget_guard", fail_if_called)

    result = await run_risk_stage(db_session, run.id, "NVDA")

    assert result.ok is True
    assert result.envelope.status == "VETO"

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "RISK_APPROVAL")
    )).scalar_one()
    assert stage.status == "COMPLETED"


@pytest.mark.asyncio
async def test_run_risk_stage_fails_with_no_llm_call_when_quorum_unmet(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    db_session.add(_research_synthesis(run.id))
    await db_session.commit()
    _patch_breaker_status(monkeypatch)
    _patch_risk_division(monkeypatch, [_failed_run("pos_risk"), _failed_run("event_risk")])

    async def fail_if_called(session, provider, **kwargs):
        raise AssertionError("Risk Director LLM must not be called when quorum is unmet")

    monkeypatch.setattr("app.agents.directors.risk_director.call_with_budget_guard", fail_if_called)

    result = await run_risk_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    assert "quorum" in result.failure_reason.lower()


@pytest.mark.asyncio
async def test_run_risk_stage_vetoes_and_trips_breaker_when_compliance_fails(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    db_session.add(_research_synthesis(run.id))
    await db_session.commit()
    _patch_breaker_status(monkeypatch)
    _patch_risk_division(monkeypatch, [_completed_run("pos_risk"), _completed_run("event_risk")])
    _patch_compliance(monkeypatch, passed=False, rules=[{"rule": "paper_trading_only", "passed": False, "detail": None}])
    trigger_calls = _patch_trigger_breaker(monkeypatch)

    async def fail_if_called(session, provider, **kwargs):
        raise AssertionError("Risk Director LLM must not be called when Compliance fails")

    monkeypatch.setattr("app.agents.directors.risk_director.call_with_budget_guard", fail_if_called)

    result = await run_risk_stage(db_session, run.id, "NVDA")

    assert result.ok is True
    assert result.envelope.status == "VETO"
    assert len(trigger_calls) == 1

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "RISK_APPROVAL")
    )).scalar_one()
    assert stage.status == "COMPLETED"


@pytest.mark.asyncio
async def test_run_risk_stage_fails_honestly_when_trigger_breaker_raises_after_compliance_fail(db_session, monkeypatch):
    """A Compliance FAIL is a real, deterministic breach — if we cannot even
    record the circuit-breaker trip for it, that must surface as a loud
    FAILED stage, never a silent COMPLETED that leaves the fund reporting
    ACTIVE despite an on-record breach."""
    run = await create_run(db_session, symbol="NVDA", source="manual")
    db_session.add(_research_synthesis(run.id))
    await db_session.commit()
    _patch_breaker_status(monkeypatch)
    _patch_risk_division(monkeypatch, [_completed_run("pos_risk"), _completed_run("event_risk")])
    _patch_compliance(monkeypatch, passed=False, rules=[{"rule": "paper_trading_only", "passed": False, "detail": None}])

    async def raising_trigger(session, reason, run_id):
        raise RuntimeError("db connection lost")

    monkeypatch.setattr("app.agents.directors.risk_director.trigger_breaker", raising_trigger)

    async def fail_if_called(session, provider, **kwargs):
        raise AssertionError("Risk Director LLM must not be called when Compliance fails")

    monkeypatch.setattr("app.agents.directors.risk_director.call_with_budget_guard", fail_if_called)

    result = await run_risk_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    assert "breaker" in result.failure_reason.lower()

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "RISK_APPROVAL")
    )).scalar_one()
    assert stage.status == "FAILED"


@pytest.mark.asyncio
async def test_run_risk_stage_fails_when_director_llm_call_fails(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    db_session.add(_research_synthesis(run.id))
    await db_session.commit()
    _patch_breaker_status(monkeypatch)
    _patch_risk_division(monkeypatch, [_completed_run("pos_risk"), _completed_run("event_risk")])
    _patch_compliance(monkeypatch, passed=True)
    _patch_director_llm(monkeypatch, guarded_ok=False, reason="budget cap exceeded")

    result = await run_risk_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    assert "budget cap exceeded" in result.failure_reason


@pytest.mark.asyncio
async def test_run_risk_stage_persists_envelope_and_synthesis_on_approve(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    db_session.add(_research_synthesis(run.id))
    await db_session.commit()
    _patch_breaker_status(monkeypatch)
    _patch_risk_division(monkeypatch, [_completed_run("pos_risk"), _completed_run("event_risk")])
    _patch_compliance(monkeypatch, passed=True)
    _patch_director_llm(monkeypatch, guarded_ok=True, structured_output={
        "status": "APPROVE_WITH_CONDITIONS", "confidence": 70,
        "max_position_pct_nav": 0.05, "max_loss_pct_nav": 0.01, "max_contracts": None,
        "allowed_strategy_classes": ["long_equity"], "prohibited_actions": [],
        "required_exit_conditions": ["stop at -1% NAV"], "risk_flags": [],
        "key_evidence_ids": ["ev-1"], "key_conflicts": [], "summary": "Acceptable risk with conditions.",
    })

    result = await run_risk_stage(db_session, run.id, "NVDA")

    assert result.ok is True
    assert result.envelope.status == "APPROVE_WITH_CONDITIONS"
    # Real since Phase 4 M1/M2 (APEXTR-INFRA-047) -- no ledger positions
    # exist in this test, so the honest empty-book scores: dis=100 (no
    # concentration risk), var_pct_nav=0 (no exposure, no tail loss).
    assert result.envelope.dis_before == 100.0
    assert result.envelope.var_before_pct_nav == 0.0
    # dis_min_after/var_max_after_pct_nav stay null until M3's real trade
    # candidates give post-construction impact something to project against.
    assert result.envelope.dis_min_after is None
    assert result.envelope.var_max_after_pct_nav is None
    assert result.synthesis.director_id == DIRECTOR_ID
    assert result.synthesis.stance == "APPROVE_WITH_CONDITIONS"

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "RISK_APPROVAL")
    )).scalar_one()
    assert stage.status == "COMPLETED"
    assert stage.payload_ref == result.envelope.id

    persisted = (await db_session.execute(
        select(RiskEnvelope).where(RiskEnvelope.run_id == run.id)
    )).scalar_one()
    assert persisted.status == "APPROVE_WITH_CONDITIONS"


@pytest.mark.asyncio
async def test_run_risk_stage_does_not_trip_breaker_on_llm_judged_veto(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    db_session.add(_research_synthesis(run.id))
    await db_session.commit()
    _patch_breaker_status(monkeypatch)
    _patch_risk_division(monkeypatch, [_completed_run("pos_risk"), _completed_run("event_risk")])
    _patch_compliance(monkeypatch, passed=True)
    trigger_calls = _patch_trigger_breaker(monkeypatch)
    _patch_director_llm(monkeypatch, guarded_ok=True, structured_output={
        "status": "VETO", "confidence": 80,
        "max_position_pct_nav": None, "max_loss_pct_nav": None, "max_contracts": None,
        "allowed_strategy_classes": [], "prohibited_actions": ["all exposure-increasing actions"],
        "required_exit_conditions": [], "risk_flags": ["thesis conviction too weak for the elevated volatility read"],
        "key_evidence_ids": [], "key_conflicts": [], "summary": "Qualitative judgment call, not a hard-rule breach.",
    })

    result = await run_risk_stage(db_session, run.id, "NVDA")

    assert result.ok is True
    assert result.envelope.status == "VETO"
    assert len(trigger_calls) == 0
