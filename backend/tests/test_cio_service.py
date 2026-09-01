"""Minimal CIO stage — PRD §12.5/D53. Spec: APEXTR-INFRA-022.

Phase 1 only builds the Analysis stage (specialists + Analyst Director); the
CIO here consumes only that single division's synthesis. Per D53, only a
full five-stage committee produces an actionable recommendation, so this
stage's output is backend-hardcoded to decision="NO_TRADE"/actionable=False
regardless of what the LLM says — the CIOLLMOutput schema doesn't even give
the LLM a decision/instrument/candidate field to fill in, mirroring the
Analyst Director's own agreement_pct/member_contributions being computed in
code rather than trusted from LLM arithmetic.

supporting_evidence_ids/contradicting_evidence_ids returned by the LLM are
filtered against the DirectorSynthesis's own already-filtered
key_evidence_ids — an NFR-0001 safeguard against a hallucinated id, applied
one layer further than the Director's own filtering.
"""
import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.agents.cio.service import (
    CIO_ID,
    _ESTIMATED_TOKENS_IN,
    _build_director_contributions,
    _build_stage_coverage,
    _filter_evidence_ids,
    run_cio_stage,
)
from app.agents.directors.analyst_director import DIRECTOR_ID
from app.agents.directors.research_director import DIRECTOR_ID as RESEARCH_DIRECTOR_ID
from app.agents.directors.risk_director import DIRECTOR_ID as RISK_DIRECTOR_ID
from app.agents.providers.base import LLMResult
from app.pipeline.models import CioRecommendation, DirectorSynthesis, PipelineStage
from app.pipeline.service import advance_stage, create_run
from app.risk.models import RiskEnvelope


def _make_synthesis(run_id, director_id=DIRECTOR_ID, stance="BULLISH", confidence=74, agreement_pct=67,
                     key_evidence_ids=("ev-1",)):
    now = datetime.now(UTC)
    return DirectorSynthesis(
        id=uuid.uuid4(), run_id=run_id, director_id=director_id, stance=stance, confidence=confidence,
        agreement_pct=agreement_pct, member_contributions=[], key_evidence_ids=list(key_evidence_ids),
        key_conflicts=[], summary="News and tech both bullish; macro neutral.", created_at=now, updated_at=now,
    )


def _make_research_synthesis(run_id, stance="BULLISH", confidence=60, key_evidence_ids=("ev-1",)):
    return _make_synthesis(
        run_id, director_id=RESEARCH_DIRECTOR_ID, stance=stance, confidence=confidence,
        key_evidence_ids=key_evidence_ids,
    )


def _make_risk_synthesis(run_id, stance="APPROVE", confidence=80, key_evidence_ids=("ev-1",)):
    return _make_synthesis(
        run_id, director_id=RISK_DIRECTOR_ID, stance=stance, confidence=confidence,
        key_evidence_ids=key_evidence_ids,
    )


def _make_risk_envelope(run_id, symbol="NVDA", status="APPROVE", risk_flags=("DIS/VaR unavailable — no portfolio ledger connected (Phase 4)",)):
    now = datetime.now(UTC)
    return RiskEnvelope(
        id=uuid.uuid4(), run_id=run_id, symbol=symbol, status=status,
        max_position_pct_nav=5.0, max_loss_pct_nav=2.0, max_contracts=None,
        allowed_strategy_classes=["long_equity"], prohibited_actions=[],
        required_exit_conditions=["stop at -2% NAV"], risk_flags=list(risk_flags),
        dis_before=None, dis_min_after=None, var_before_pct_nav=None, var_max_after_pct_nav=None,
        created_at=now, updated_at=now,
    )


# --- token budgeting ---------------------------------------------------------

def test_estimated_tokens_in_is_conservative_for_three_director_syntheses():
    # Code-review finding (APEXTR-INFRA-035), now extended for M4
    # (APEXTR-INFRA-040): the CIO's context carries three full syntheses as
    # of Risk Director integration (three summaries, key_conflicts, and
    # key_evidence_ids lists). An estimate that's too low risks admitting a
    # real spend that should have been rejected by the monthly hard cap.
    assert _ESTIMATED_TOKENS_IN >= 3200


# --- pure function: evidence id filtering -----------------------------------

def test_filter_evidence_ids_drops_ids_not_in_the_directors_pool():
    filtered = _filter_evidence_ids(["ev-1", "ev-hallucinated"], ["ev-1", "ev-2"])
    assert filtered == ["ev-1"]


def test_filter_evidence_ids_returns_empty_list_when_nothing_survives_filtering():
    assert _filter_evidence_ids(["ev-nonexistent"], ["ev-1"]) == []


# --- pure function: director_contributions ----------------------------------

def test_build_director_contributions_gives_a_single_director_full_weight():
    synthesis = _make_synthesis(uuid.uuid4(), stance="BEARISH", confidence=61)
    contributions = _build_director_contributions([synthesis])

    assert contributions == [{"director_id": DIRECTOR_ID, "weight_pct": 100, "stance": "BEARISH", "confidence": 61}]


def test_build_director_contributions_splits_weight_evenly_across_two_directors():
    run_id = uuid.uuid4()
    analyst = _make_synthesis(run_id, stance="BULLISH", confidence=74)
    research = _make_research_synthesis(run_id, stance="BEARISH", confidence=60)

    contributions = _build_director_contributions([analyst, research])

    assert contributions == [
        {"director_id": DIRECTOR_ID, "weight_pct": 50, "stance": "BULLISH", "confidence": 74},
        {"director_id": RESEARCH_DIRECTOR_ID, "weight_pct": 50, "stance": "BEARISH", "confidence": 60},
    ]


def test_build_director_contributions_splits_weight_across_three_directors_as_of_m4(): # APEXTR-INFRA-040
    run_id = uuid.uuid4()
    analyst = _make_synthesis(run_id, stance="BULLISH", confidence=74)
    research = _make_research_synthesis(run_id, stance="BEARISH", confidence=60)
    risk = _make_risk_synthesis(run_id, stance="APPROVE", confidence=80)

    contributions = _build_director_contributions([analyst, research, risk])

    assert contributions == [
        {"director_id": DIRECTOR_ID, "weight_pct": 34, "stance": "BULLISH", "confidence": 74},
        {"director_id": RESEARCH_DIRECTOR_ID, "weight_pct": 33, "stance": "BEARISH", "confidence": 60},
        {"director_id": RISK_DIRECTOR_ID, "weight_pct": 33, "stance": "APPROVE", "confidence": 80},
    ]


# --- pure function: stage_coverage -------------------------------------------

def test_build_stage_coverage_reflects_each_stages_real_status():
    now = datetime.now(UTC)
    stages = [
        PipelineStage(id=uuid.uuid4(), run_id=uuid.uuid4(), stage="ANALYSIS", status="COMPLETED",
                       created_at=now, updated_at=now),
        PipelineStage(id=uuid.uuid4(), run_id=uuid.uuid4(), stage="RESEARCH_DEBATE", status="NOT_IMPLEMENTED",
                       created_at=now, updated_at=now),
        PipelineStage(id=uuid.uuid4(), run_id=uuid.uuid4(), stage="CIO_REVIEW", status="RUNNING",
                       created_at=now, updated_at=now),
    ]
    coverage = _build_stage_coverage(stages)

    assert coverage == {"ANALYSIS": "COMPLETED", "RESEARCH_DEBATE": "NOT_IMPLEMENTED", "CIO_REVIEW": "RUNNING"}


# --- integration: run_cio_stage ----------------------------------------------

def _patch_cio_llm(monkeypatch, guarded_ok, structured_output=None, reason=None):
    from app.agents.providers.budget_guard import GuardedGenerateResult

    async def fake_call_with_budget_guard(session, provider, **kwargs):
        if not guarded_ok:
            return GuardedGenerateResult(ok=False, result=None, reason=reason)
        return GuardedGenerateResult(
            ok=True,
            result=LLMResult(
                structured_output=structured_output, tokens_in=80, tokens_out=40, cache_tokens=0,
                latency_ms=150.0, estimated_cost_usd=Decimal("0"), provider_request_id="msg_1", model="claude-sonnet-5",
            ),
            reason=None,
        )

    monkeypatch.setattr("app.agents.cio.service.call_with_budget_guard", fake_call_with_budget_guard)


@pytest.mark.asyncio
async def test_run_cio_stage_fails_the_stage_with_no_llm_call_when_analyst_synthesis_is_missing(
    db_session, monkeypatch
):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    # ANALYSIS never completed -> no DirectorSynthesis row exists for this run.
    llm_was_called = False

    async def fail_if_called(session, provider, **kwargs):
        nonlocal llm_was_called
        llm_was_called = True
        raise AssertionError("CIO LLM must not be called when no Analyst Director synthesis exists")

    monkeypatch.setattr("app.agents.cio.service.call_with_budget_guard", fail_if_called)

    result = await run_cio_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    assert "synthesis" in result.failure_reason.lower()
    assert llm_was_called is False

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "CIO_REVIEW")
    )).scalar_one()
    assert stage.status == "FAILED"
    assert "synthesis" in stage.detail.lower()


@pytest.mark.asyncio
async def test_run_cio_stage_fails_the_stage_with_no_llm_call_when_research_synthesis_is_missing(
    db_session, monkeypatch
):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    # Analyst synthesis exists, but RESEARCH_DEBATE never completed -> no
    # research_dir DirectorSynthesis row exists for this run.
    db_session.add(_make_synthesis(run.id))
    await db_session.commit()
    llm_was_called = False

    async def fail_if_called(session, provider, **kwargs):
        nonlocal llm_was_called
        llm_was_called = True
        raise AssertionError("CIO LLM must not be called when no Research Director synthesis exists")

    monkeypatch.setattr("app.agents.cio.service.call_with_budget_guard", fail_if_called)

    result = await run_cio_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    assert "research" in result.failure_reason.lower()
    assert llm_was_called is False

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "CIO_REVIEW")
    )).scalar_one()
    assert stage.status == "FAILED"


@pytest.mark.asyncio
async def test_run_cio_stage_fails_the_stage_with_no_llm_call_when_risk_synthesis_is_missing(
    db_session, monkeypatch
):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    # Analyst + Research syntheses exist, but RISK_APPROVAL never completed
    # -> no risk_dir DirectorSynthesis row exists for this run.
    db_session.add(_make_synthesis(run.id))
    db_session.add(_make_research_synthesis(run.id))
    await db_session.commit()
    llm_was_called = False

    async def fail_if_called(session, provider, **kwargs):
        nonlocal llm_was_called
        llm_was_called = True
        raise AssertionError("CIO LLM must not be called when no Risk Director synthesis exists")

    monkeypatch.setattr("app.agents.cio.service.call_with_budget_guard", fail_if_called)

    result = await run_cio_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    assert "risk" in result.failure_reason.lower()
    assert llm_was_called is False

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "CIO_REVIEW")
    )).scalar_one()
    assert stage.status == "FAILED"


@pytest.mark.asyncio
async def test_run_cio_stage_fails_the_stage_with_no_llm_call_when_risk_envelope_is_missing(
    db_session, monkeypatch
):
    # A risk_dir DirectorSynthesis row exists but its companion RiskEnvelope
    # doesn't -- risk_director.py always persists both in the same commit, so
    # this is a data-inconsistency case, not a realistic one, but the CIO
    # must fail closed rather than silently emit a null risk_summary here.
    run = await create_run(db_session, symbol="NVDA", source="manual")
    db_session.add(_make_synthesis(run.id))
    db_session.add(_make_research_synthesis(run.id))
    db_session.add(_make_risk_synthesis(run.id))
    await db_session.commit()
    llm_was_called = False

    async def fail_if_called(session, provider, **kwargs):
        nonlocal llm_was_called
        llm_was_called = True
        raise AssertionError("CIO LLM must not be called when no RiskEnvelope exists")

    monkeypatch.setattr("app.agents.cio.service.call_with_budget_guard", fail_if_called)

    result = await run_cio_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    assert "riskenvelope" in result.failure_reason.lower()
    assert llm_was_called is False


@pytest.mark.asyncio
async def test_run_cio_stage_fails_the_stage_when_cio_llm_call_fails(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    db_session.add(_make_synthesis(run.id))
    db_session.add(_make_research_synthesis(run.id))
    db_session.add(_make_risk_synthesis(run.id))
    db_session.add(_make_risk_envelope(run.id))
    await db_session.commit()
    _patch_cio_llm(monkeypatch, guarded_ok=False, reason="budget cap exceeded")

    result = await run_cio_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    assert "budget cap exceeded" in result.failure_reason

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "CIO_REVIEW")
    )).scalar_one()
    assert stage.status == "FAILED"


@pytest.mark.asyncio
async def test_run_cio_stage_fails_the_stage_when_llm_output_never_validates(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    db_session.add(_make_synthesis(run.id))
    db_session.add(_make_research_synthesis(run.id))
    db_session.add(_make_risk_synthesis(run.id))
    db_session.add(_make_risk_envelope(run.id))
    await db_session.commit()
    # ClaudeProvider already exhausted its one FR-1120 repair retry internally
    # and gives up: guarded.ok is True but structured_output is None.
    _patch_cio_llm(monkeypatch, guarded_ok=True, structured_output=None)

    result = await run_cio_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "CIO_REVIEW")
    )).scalar_one()
    assert stage.status == "FAILED"


@pytest.mark.asyncio
async def test_run_cio_stage_persists_a_non_actionable_no_trade_recommendation_on_success(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    # Realistic precondition: ANALYSIS and RESEARCH_DEBATE actually completed
    # before CIO review runs.
    await advance_stage(db_session, run.id, "ANALYSIS", "RUNNING")
    await advance_stage(db_session, run.id, "ANALYSIS", "COMPLETED")
    await advance_stage(db_session, run.id, "RESEARCH_DEBATE", "RUNNING")
    await advance_stage(db_session, run.id, "RESEARCH_DEBATE", "COMPLETED")
    db_session.add(_make_synthesis(run.id, key_evidence_ids=["ev-news-1"]))
    db_session.add(_make_research_synthesis(run.id, key_evidence_ids=["ev-news-1"]))
    db_session.add(_make_risk_synthesis(run.id, key_evidence_ids=["ev-news-1"]))
    db_session.add(_make_risk_envelope(run.id))
    await db_session.commit()
    _patch_cio_llm(monkeypatch, guarded_ok=True, structured_output={
        "thesis": "Analyst division leans bullish on strong news and technical alignment; Research "
                  "debate narrowly agrees; Risk approves with standard conditions; no trade conclusion "
                  "is drawn since a full Trading review has not run.",
        "confidence": 70,
        "supporting_evidence_ids": ["ev-news-1", "ev-hallucinated"],
        "contradicting_evidence_ids": [],
    })

    result = await run_cio_stage(db_session, run.id, "NVDA")

    assert result.ok is True
    rec = result.recommendation
    assert rec.decision == "NO_TRADE"
    assert rec.actionable is False
    assert rec.instrument is None
    assert rec.candidate is None
    assert rec.risk_summary["status"] == "APPROVE"
    assert rec.risk_summary["max_position_pct_nav"] == 5.0
    assert rec.risk_summary["dis_before"] is None  # no portfolio ledger yet (Phase 4) -- honest null, not fabricated
    assert rec.invalidation_conditions == []
    assert rec.exit_triggers == []
    assert rec.confidence == 70
    assert rec.supporting_evidence_ids == ["ev-news-1"]  # hallucinated id dropped
    assert rec.director_contributions == [
        {"director_id": DIRECTOR_ID, "weight_pct": 34, "stance": "BULLISH", "confidence": 74},
        {"director_id": RESEARCH_DIRECTOR_ID, "weight_pct": 33, "stance": "BULLISH", "confidence": 60},
        {"director_id": RISK_DIRECTOR_ID, "weight_pct": 33, "stance": "APPROVE", "confidence": 80},
    ]
    assert rec.stage_coverage["ANALYSIS"] == "COMPLETED"
    assert rec.stage_coverage["RESEARCH_DEBATE"] == "COMPLETED"
    # Snapshotted while building the recommendation, before CIO_REVIEW's own
    # final advance_stage(COMPLETED) call below — so it reads RUNNING here,
    # an honest snapshot of stage_coverage at generation time, not a lie.
    assert rec.stage_coverage["CIO_REVIEW"] == "RUNNING"

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "CIO_REVIEW")
    )).scalar_one()
    assert stage.status == "COMPLETED"
    assert stage.payload_ref == rec.id

    persisted = (await db_session.execute(
        select(CioRecommendation).where(CioRecommendation.run_id == run.id)
    )).scalar_one()
    assert persisted.thesis.startswith("Analyst division leans bullish")


@pytest.mark.asyncio
async def test_run_cio_stage_fails_the_stage_when_cio_llm_call_raises_unexpectedly(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    db_session.add(_make_synthesis(run.id))
    db_session.add(_make_research_synthesis(run.id))
    db_session.add(_make_risk_synthesis(run.id))
    db_session.add(_make_risk_envelope(run.id))
    await db_session.commit()

    async def raising_call_with_budget_guard(session, provider, **kwargs):
        raise RuntimeError("simulated record_actual failure after a successful, billed call")

    monkeypatch.setattr("app.agents.cio.service.call_with_budget_guard", raising_call_with_budget_guard)

    result = await run_cio_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    assert "cio llm call" in result.failure_reason.lower()

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "CIO_REVIEW")
    )).scalar_one()
    assert stage.status == "FAILED"


@pytest.mark.asyncio
async def test_run_cio_stage_fails_the_stage_when_recommendation_persistence_raises_unexpectedly(
    db_session, monkeypatch
):
    # Same "money already spent, don't lose the failure" precedent as the
    # Analyst Director and the cost ledger fixes earlier this session.
    run = await create_run(db_session, symbol="NVDA", source="manual")
    run_id = run.id  # captured before the rollback below expires `run`
    db_session.add(_make_synthesis(run_id))
    db_session.add(_make_research_synthesis(run_id))
    db_session.add(_make_risk_synthesis(run_id))
    db_session.add(_make_risk_envelope(run_id))
    await db_session.commit()
    _patch_cio_llm(monkeypatch, guarded_ok=True, structured_output={
        "thesis": "t", "confidence": 70, "supporting_evidence_ids": [], "contradicting_evidence_ids": [],
    })

    original_commit = db_session.commit
    call_count = {"n": 0}

    async def flaky_commit():
        call_count["n"] += 1
        # Synthesis setup's own commit above already ran before this patch was
        # installed, so the first commit seen here is advance_stage(RUNNING)'s;
        # the second is the recommendation persist — the LLM call itself is
        # fully stubbed by _patch_cio_llm and never touches db_session.commit.
        if call_count["n"] == 2:
            raise RuntimeError("simulated DB failure persisting recommendation")
        return await original_commit()

    monkeypatch.setattr(db_session, "commit", flaky_commit)

    result = await run_cio_stage(db_session, run_id, "NVDA")

    assert result.ok is False
    assert "persist" in result.failure_reason.lower()

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run_id, PipelineStage.stage == "CIO_REVIEW")
    )).scalar_one()
    assert stage.status == "FAILED"


@pytest.mark.asyncio
async def test_run_cio_stage_stays_non_actionable_when_risk_envelope_is_a_veto(db_session, monkeypatch):
    """PRD §11.8: Risk veto is a separate authority that cannot be diluted by
    weight -- a VETO'd run must never come out of the CIO stage looking
    actionable, regardless of how bullish the Analyst/Research divisions
    were. Phase 3 already holds this structurally (actionable is hardcoded
    False), but this pins it as an explicit, behavioral regression rather
    than an implicit fact of today's code (mirrors the AST-based invariant
    test below, from a different angle)."""
    run = await create_run(db_session, symbol="NVDA", source="manual")
    db_session.add(_make_synthesis(run.id, stance="BULLISH", confidence=95, key_evidence_ids=["ev-news-1"]))
    db_session.add(_make_research_synthesis(run.id, stance="BULLISH", confidence=90, key_evidence_ids=["ev-news-1"]))
    db_session.add(_make_risk_synthesis(run.id, stance="VETO", confidence=100, key_evidence_ids=["ev-news-1"]))
    db_session.add(_make_risk_envelope(
        run.id, status="VETO",
        risk_flags=["compliance_failed:paper_trading_only", "DIS/VaR unavailable — no portfolio ledger connected (Phase 4)"],
    ))
    await db_session.commit()
    _patch_cio_llm(monkeypatch, guarded_ok=True, structured_output={
        "thesis": "Analyst and Research both lean strongly bullish, but Risk vetoed on a Compliance breach.",
        "confidence": 90,
        "supporting_evidence_ids": ["ev-news-1"],
        "contradicting_evidence_ids": [],
    })

    result = await run_cio_stage(db_session, run.id, "NVDA")

    assert result.ok is True
    rec = result.recommendation
    assert rec.actionable is False
    assert rec.decision == "NO_TRADE"
    assert rec.risk_summary["status"] == "VETO"
    assert "compliance_failed:paper_trading_only" in rec.risk_summary["risk_flags"]


def test_cio_recommendation_actionable_is_a_hardcoded_literal_not_derived_from_risk_status():
    """PRD D53: only a full five-stage committee produces an actionable
    recommendation. Phase 3 reaches CIO_REVIEW with three of five stages
    real, so `actionable` must stay a hardcoded False literal -- never
    derived from RiskEnvelope.status or anything else that could
    accidentally let a VETO'd run look actionable in some future edit.
    Mirrors test_cio_service_module_never_imports_agentrun's
    structural-invariant style: parses the actual AST rather than trusting
    a comment or a single behavioral test to catch a regression."""
    import ast
    import inspect

    import app.agents.cio.service as cio_service

    tree = ast.parse(inspect.getsource(cio_service))
    call_nodes = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "CioRecommendation"
    ]
    assert len(call_nodes) == 1
    actionable_kwarg = next(kw for kw in call_nodes[0].keywords if kw.arg == "actionable")
    assert isinstance(actionable_kwarg.value, ast.Constant)
    assert actionable_kwarg.value.value is False


def test_cio_service_module_never_imports_agentrun():
    """Phase 2 exit criterion (PRD §31): 'no direct specialist-to-CIO action
    remains'. cio/service.py's own docstring already states its evidence-id
    filtering works "not re-derived from AgentRun rows" -- this test makes
    that a structural, enforced fact rather than a comment someone could
    silently violate later. Checks the actual import statement's parsed
    names, not a raw substring search of the file text, since the module's
    own docstring legitimately mentions "AgentRun" in prose."""
    import ast
    import inspect

    import app.agents.cio.service as cio_service

    tree = ast.parse(inspect.getsource(cio_service))
    imported_names = {
        alias.asname or alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }

    assert "AgentRun" not in imported_names
