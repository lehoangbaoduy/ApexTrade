"""Research Director — PRD §11.8/§12.2, Handoff §11.2. Spec: APEXTR-INFRA-035.

Structurally mirrors test_analyst_director.py's integration tests: quorum
gate before any LLM call, real Claude call via call_with_budget_guard,
deterministic agreement_pct/member_contributions computed via the same
shared synthesis_helpers used by the Analyst Director, LLM-driven
stance/summary/key_conflicts as the genuine adversarial judgment (per
docs/IMPLEMENTATION_PLAN.md's Phase 1 M8 standing note: "Research is
adversarial Bull/Bear debate, not a weighted mean").

Unlike the Analyst Director, this stage additionally requires an existing
analyst_dir DirectorSynthesis row before it can even run Bull/Bear (they
have nothing else to argue from) — that precondition is checked first, with
no LLM call at all if it's missing.
"""
import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.agents.directors.analyst_director import DIRECTOR_ID as ANALYST_DIRECTOR_ID
from app.agents.directors.research_director import DIRECTOR_ID, run_research_stage
from app.agents.providers.base import LLMResult
from app.pipeline.models import AgentRun, DirectorSynthesis, PipelineStage
from app.pipeline.service import advance_stage, create_run


def _analyst_synthesis(run_id, key_evidence_ids=("ev-1",)):
    now = datetime.now(UTC)
    return DirectorSynthesis(
        id=uuid.uuid4(), run_id=run_id, director_id=ANALYST_DIRECTOR_ID,
        stance="BULLISH", confidence=70, agreement_pct=100, member_contributions=[],
        key_evidence_ids=list(key_evidence_ids), key_conflicts=[], summary="Analyst synthesis.",
        created_at=now, updated_at=now,
    )


def _completed_run(agent_id, rating, confidence=70, evidence_ids=()):
    return AgentRun(
        id=uuid.uuid4(), run_id=uuid.uuid4(), agent_id=agent_id, status="COMPLETED",
        output={
            "agent_id": agent_id, "symbol": "NVDA", "run_id": "r", "signal": 0.4,
            "rating": rating, "confidence": confidence, "summary": "s",
            "evidence": [{"evidence_id": eid, "type": "t", "claim": "c", "source_timestamp": "2026-01-01"}
                         for eid in evidence_ids],
            "contradictions": [], "outputs": [],
        },
        created_at=datetime.now(UTC), updated_at=datetime.now(UTC),
    )


def _failed_run(agent_id):
    return AgentRun(
        id=uuid.uuid4(), run_id=uuid.uuid4(), agent_id=agent_id, status="FAILED",
        output={"error": "boom"}, created_at=datetime.now(UTC), updated_at=datetime.now(UTC),
    )


def _patch_research_division(monkeypatch, agent_runs):
    async def fake_run_research_division(session, run_id, analyst_synthesis):
        return agent_runs

    monkeypatch.setattr(
        "app.agents.directors.research_director.run_research_division", fake_run_research_division
    )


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

    monkeypatch.setattr(
        "app.agents.directors.research_director.call_with_budget_guard", fake_call_with_budget_guard
    )


@pytest.mark.asyncio
async def test_run_research_stage_fails_with_no_llm_call_when_analyst_synthesis_is_missing(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    # ANALYSIS never completed -> no analyst_dir DirectorSynthesis row exists.
    llm_was_called = False

    async def fail_if_called(session, provider, **kwargs):
        nonlocal llm_was_called
        llm_was_called = True
        raise AssertionError("Research Director LLM must not be called with no Analyst synthesis to argue from")

    monkeypatch.setattr("app.agents.directors.research_director.call_with_budget_guard", fail_if_called)

    result = await run_research_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    assert "analyst" in result.failure_reason.lower()
    assert llm_was_called is False

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "RESEARCH_DEBATE")
    )).scalar_one()
    assert stage.status == "FAILED"


@pytest.mark.asyncio
async def test_run_research_stage_fails_with_no_llm_call_when_quorum_unmet(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    db_session.add(_analyst_synthesis(run.id))
    await db_session.commit()
    # Both required Active seats (bull_researcher/bear_researcher) failed.
    _patch_research_division(monkeypatch, [_failed_run("bull_researcher"), _failed_run("bear_researcher")])
    llm_was_called = False

    async def fail_if_called(session, provider, **kwargs):
        nonlocal llm_was_called
        llm_was_called = True
        raise AssertionError("Research Director LLM must not be called when quorum is unmet")

    monkeypatch.setattr("app.agents.directors.research_director.call_with_budget_guard", fail_if_called)

    result = await run_research_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    assert "quorum" in result.failure_reason.lower()
    assert llm_was_called is False

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "RESEARCH_DEBATE")
    )).scalar_one()
    assert stage.status == "FAILED"
    assert "quorum" in stage.detail.lower()


@pytest.mark.asyncio
async def test_run_research_stage_fails_when_director_llm_call_fails(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    db_session.add(_analyst_synthesis(run.id))
    await db_session.commit()
    _patch_research_division(monkeypatch, [_completed_run("bull_researcher", "BULLISH"), _completed_run("bear_researcher", "BEARISH")])
    _patch_director_llm(monkeypatch, guarded_ok=False, reason="budget cap exceeded")

    result = await run_research_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    assert "budget cap exceeded" in result.failure_reason

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "RESEARCH_DEBATE")
    )).scalar_one()
    assert stage.status == "FAILED"


@pytest.mark.asyncio
async def test_run_research_stage_fails_when_llm_output_never_validates(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    db_session.add(_analyst_synthesis(run.id))
    await db_session.commit()
    _patch_research_division(monkeypatch, [_completed_run("bull_researcher", "BULLISH"), _completed_run("bear_researcher", "BEARISH")])
    _patch_director_llm(monkeypatch, guarded_ok=True, structured_output=None)

    result = await run_research_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "RESEARCH_DEBATE")
    )).scalar_one()
    assert stage.status == "FAILED"


@pytest.mark.asyncio
async def test_run_research_stage_persists_synthesis_and_completes_the_stage_on_success(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    db_session.add(_analyst_synthesis(run.id))
    await db_session.commit()
    agent_runs = [
        _completed_run("bull_researcher", "BULLISH", evidence_ids=["ev-1"]),
        _completed_run("bear_researcher", "BEARISH", evidence_ids=["ev-1"]),
    ]
    _patch_research_division(monkeypatch, agent_runs)
    _patch_director_llm(monkeypatch, guarded_ok=True, structured_output={
        "stance": "BULLISH", "confidence": 65,
        "key_evidence_ids": ["ev-1", "ev-hallucinated"],
        "key_conflicts": ["Bull cites strong momentum; Bear cites the same evidence as overextended."],
        "summary": "Bull case narrowly outweighs Bear's on the same underlying evidence.",
    })

    result = await run_research_stage(db_session, run.id, "NVDA")

    assert result.ok is True
    assert result.synthesis.director_id == DIRECTOR_ID
    assert result.synthesis.stance == "BULLISH"
    assert result.synthesis.confidence == 65
    assert result.synthesis.agreement_pct == 50  # bull BULLISH vs bear BEARISH: 1/2 plurality
    assert result.synthesis.key_evidence_ids == ["ev-1"]  # hallucinated id dropped
    assert result.synthesis.key_conflicts == [
        "Bull cites strong momentum; Bear cites the same evidence as overextended."
    ]
    assert sum(c["weight_pct"] for c in result.synthesis.member_contributions) == 100

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "RESEARCH_DEBATE")
    )).scalar_one()
    assert stage.status == "COMPLETED"
    assert stage.payload_ref == result.synthesis.id

    persisted = (await db_session.execute(
        select(DirectorSynthesis).where(DirectorSynthesis.run_id == run.id, DirectorSynthesis.director_id == DIRECTOR_ID)
    )).scalar_one()
    assert persisted.summary == "Bull case narrowly outweighs Bear's on the same underlying evidence."


@pytest.mark.asyncio
async def test_run_research_stage_fails_when_synthesis_persistence_raises_unexpectedly(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    run_id = run.id
    db_session.add(_analyst_synthesis(run.id))
    await db_session.commit()
    _patch_research_division(monkeypatch, [_completed_run("bull_researcher", "BULLISH"), _completed_run("bear_researcher", "BEARISH")])
    _patch_director_llm(monkeypatch, guarded_ok=True, structured_output={
        "stance": "BULLISH", "confidence": 60, "key_evidence_ids": [], "key_conflicts": [], "summary": "s",
    })

    original_commit = db_session.commit
    call_count = {"n": 0}

    async def flaky_commit():
        call_count["n"] += 1
        if call_count["n"] == 2:  # 1st commit is advance_stage(RUNNING); 2nd is the synthesis persist
            raise RuntimeError("simulated DB failure persisting synthesis")
        return await original_commit()

    monkeypatch.setattr(db_session, "commit", flaky_commit)

    result = await run_research_stage(db_session, run_id, "NVDA")

    assert result.ok is False
    assert "persist" in result.failure_reason.lower()

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run_id, PipelineStage.stage == "RESEARCH_DEBATE")
    )).scalar_one()
    assert stage.status == "FAILED"


@pytest.mark.asyncio
async def test_run_research_stage_self_heals_a_pre_cutover_not_implemented_stage_row(db_session, monkeypatch):
    # Code-review finding (APEXTR-INFRA-035): a run created before this
    # milestone shipped had its RESEARCH_DEBATE PipelineStage row seeded
    # NOT_IMPLEMENTED under the old STAGES_IMPLEMENTED_THIS_PHASE.
    # PIPELINE_STAGE_LIFECYCLE has no outgoing transition from
    # NOT_IMPLEMENTED, so any such run still QUEUED/RUNNING at deploy time
    # would otherwise have this stage permanently stuck the first time the
    # driver tries to advance it -- silently wasting the already-billed
    # ANALYSIS call. This must self-heal, not require a separate migration
    # to have already run first.
    run = await create_run(db_session, symbol="NVDA", source="manual")
    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "RESEARCH_DEBATE")
    )).scalar_one()
    stage.status = "NOT_IMPLEMENTED"
    await db_session.commit()

    db_session.add(_analyst_synthesis(run.id))
    await db_session.commit()
    _patch_research_division(monkeypatch, [_completed_run("bull_researcher", "BULLISH"), _completed_run("bear_researcher", "BEARISH")])
    _patch_director_llm(monkeypatch, guarded_ok=True, structured_output={
        "stance": "BULLISH", "confidence": 60, "key_evidence_ids": [], "key_conflicts": [], "summary": "s",
    })

    result = await run_research_stage(db_session, run.id, "NVDA")

    assert result.ok is True
    stage_after = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "RESEARCH_DEBATE")
    )).scalar_one()
    assert stage_after.status == "COMPLETED"


@pytest.mark.asyncio
async def test_run_research_stage_uses_a_director_specific_purpose_label(db_session, monkeypatch):
    # Code-review finding: llm_spend has no agent_id column, so purpose is
    # the only way to break Analyst vs. Research Director spend apart in the
    # cost ledger -- they must not share the same purpose string.
    from app.agents.providers.budget_guard import GuardedGenerateResult

    run = await create_run(db_session, symbol="NVDA", source="manual")
    db_session.add(_analyst_synthesis(run.id))
    await db_session.commit()
    _patch_research_division(monkeypatch, [_completed_run("bull_researcher", "BULLISH"), _completed_run("bear_researcher", "BEARISH")])
    captured = {}

    async def capturing_call_with_budget_guard(session, provider, **kwargs):
        captured["purpose"] = kwargs.get("purpose")
        return GuardedGenerateResult(ok=False, result=None, reason="stop here")

    monkeypatch.setattr("app.agents.directors.research_director.call_with_budget_guard", capturing_call_with_budget_guard)

    await run_research_stage(db_session, run.id, "NVDA")

    assert captured["purpose"] == "research_director_synthesis"


@pytest.mark.asyncio
async def test_run_research_stage_fails_when_director_llm_call_raises_unexpectedly(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    db_session.add(_analyst_synthesis(run.id))
    await db_session.commit()
    _patch_research_division(monkeypatch, [_completed_run("bull_researcher", "BULLISH"), _completed_run("bear_researcher", "BEARISH")])

    async def raising_call_with_budget_guard(session, provider, **kwargs):
        raise RuntimeError("simulated record_actual failure after a successful, billed call")

    monkeypatch.setattr(
        "app.agents.directors.research_director.call_with_budget_guard", raising_call_with_budget_guard
    )

    result = await run_research_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    assert "research director llm call" in result.failure_reason.lower()

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "RESEARCH_DEBATE")
    )).scalar_one()
    assert stage.status == "FAILED"
