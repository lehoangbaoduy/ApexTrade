"""Analyst Director — PRD §11.8/§12.2. Spec: APEXTR-INFRA-020.

agreement_pct is the pool-internal plurality share among valid (Active +
COMPLETED) specialists' ratings, computed BEFORE the Director LLM call —
independent of the LLM's chosen stance (a Director-stance-dependent
definition would be circular: three specialists split 1/1/1 would read
agreement_pct=33 no matter which stance the LLM picks).

member_contributions uses equal-weight normalization among valid specialists
(no server-side per-agent blend-weight config exists yet — confirmed via
grep of app/config_/*), largest-remainder rounding to sum to exactly 100.
Every division member appears in the trace (PAUSED/FAILED/NOT_IMPLEMENTED
rows get weight_pct=0, rating=None, confidence=None) per PRD §11.8's
"shadow/malformed/failed outputs receive 0" — the trace is not silently
truncated to only the specialists that succeeded.

key_evidence_ids returned by the LLM are filtered to only ids actually
present in the pooled valid specialists' evidence — an NFR-0001 safeguard
against a hallucinated evidence_id. An empty result after filtering is an
accepted honest outcome, not a stage failure (pinned explicitly below).
"""
import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.agents.directors.analyst_director import (
    DIRECTOR_ID,
    _build_member_contributions,
    _compute_agreement_pct,
    _filter_evidence_ids,
    run_analysis_stage,
)
from app.agents.providers.base import LLMResult
from app.pipeline.models import AgentRun, DirectorSynthesis, PipelineStage
from app.pipeline.service import create_run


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


def _not_implemented_run(agent_id):
    return AgentRun(
        id=uuid.uuid4(), run_id=uuid.uuid4(), agent_id=agent_id, status="NOT_IMPLEMENTED",
        output=None, created_at=datetime.now(UTC), updated_at=datetime.now(UTC),
    )


# --- pure function: agreement_pct -------------------------------------------

def test_agreement_pct_is_100_when_all_valid_specialists_agree():
    valid = [_completed_run("news", "BULLISH"), _completed_run("tech", "BULLISH")]
    assert _compute_agreement_pct(valid) == 100


def test_agreement_pct_is_plurality_share_independent_of_any_stance():
    # 2 BULLISH / 1 BEARISH / 1 NEUTRAL among 4 valid specialists -> 50,
    # regardless of what stance the Director LLM later picks.
    valid = [
        _completed_run("news", "BULLISH"), _completed_run("tech", "BULLISH"),
        _completed_run("macro", "BEARISH"),
    ]
    assert _compute_agreement_pct(valid) == round(100 * 2 / 3)


def test_agreement_pct_is_zero_for_no_valid_specialists():
    assert _compute_agreement_pct([]) == 0


# --- pure function: member_contributions ------------------------------------

def test_member_contributions_normalizes_weights_to_sum_to_100():
    agent_runs = [_completed_run("news", "BULLISH"), _completed_run("tech", "BULLISH"),
                  _completed_run("macro", "NEUTRAL")]
    contributions = _build_member_contributions(agent_runs, agent_runs)

    assert sum(c["weight_pct"] for c in contributions) == 100
    assert all(c["weight_pct"] > 0 for c in contributions)


def test_member_contributions_gives_zero_weight_to_failed_and_paused_and_not_implemented():
    valid = [_completed_run("news", "BULLISH")]
    agent_runs = valid + [_failed_run("tech"), _not_implemented_run("flow"), _not_implemented_run("macro")]

    contributions = _build_member_contributions(agent_runs, valid)
    by_id = {c["agent_id"]: c for c in contributions}

    assert by_id["news"]["weight_pct"] == 100
    assert by_id["tech"]["weight_pct"] == 0
    assert by_id["tech"]["rating"] is None
    assert by_id["flow"]["weight_pct"] == 0
    assert by_id["macro"]["weight_pct"] == 0
    # Every division member appears in the trace, not just the successes.
    assert len(contributions) == 4


def test_member_contributions_carries_each_valid_specialists_own_rating_and_confidence():
    agent_runs = [_completed_run("news", "BEARISH", confidence=55)]
    contributions = _build_member_contributions(agent_runs, agent_runs)

    assert contributions[0] == {"agent_id": "news", "weight_pct": 100, "rating": "BEARISH", "confidence": 55}


# --- pure function: key_evidence_ids filtering -------------------------------

def test_filter_evidence_ids_drops_ids_not_present_in_any_valid_specialists_evidence():
    valid = [_completed_run("news", "BULLISH", evidence_ids=["ev-1", "ev-2"])]
    filtered = _filter_evidence_ids(["ev-1", "ev-hallucinated"], valid)
    assert filtered == ["ev-1"]


def test_filter_evidence_ids_returns_empty_list_when_nothing_survives_filtering():
    valid = [_completed_run("news", "BULLISH", evidence_ids=["ev-1"])]
    assert _filter_evidence_ids(["ev-nonexistent"], valid) == []


# --- integration: run_analysis_stage ----------------------------------------

def _patch_specialists(monkeypatch, agent_runs):
    async def fake_run_analyst_division(session, run_id, symbol):
        return agent_runs

    monkeypatch.setattr(
        "app.agents.directors.analyst_director.run_analyst_division", fake_run_analyst_division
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
        "app.agents.directors.analyst_director.call_with_budget_guard", fake_call_with_budget_guard
    )


@pytest.mark.asyncio
async def test_run_analysis_stage_fails_the_stage_with_no_llm_call_when_quorum_unmet(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    # Only 1 of 3 required Active specialists (news/tech/macro) completed.
    agent_runs = [_completed_run("news", "BULLISH"), _failed_run("tech"), _failed_run("macro"),
                  _not_implemented_run("flow")]
    _patch_specialists(monkeypatch, agent_runs)
    llm_was_called = False

    async def fail_if_called(session, provider, **kwargs):
        nonlocal llm_was_called
        llm_was_called = True
        raise AssertionError("Director LLM must not be called when quorum is unmet")

    monkeypatch.setattr("app.agents.directors.analyst_director.call_with_budget_guard", fail_if_called)

    result = await run_analysis_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    assert "quorum" in result.failure_reason.lower()
    assert llm_was_called is False

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "ANALYSIS")
    )).scalar_one()
    assert stage.status == "FAILED"
    assert "quorum" in stage.detail.lower()


@pytest.mark.asyncio
async def test_run_analysis_stage_fails_the_stage_when_director_llm_call_fails(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    agent_runs = [_completed_run("news", "BULLISH"), _completed_run("tech", "BULLISH"),
                  _completed_run("macro", "NEUTRAL"), _not_implemented_run("flow")]
    _patch_specialists(monkeypatch, agent_runs)
    _patch_director_llm(monkeypatch, guarded_ok=False, reason="budget cap exceeded")

    result = await run_analysis_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    assert "budget cap exceeded" in result.failure_reason

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "ANALYSIS")
    )).scalar_one()
    assert stage.status == "FAILED"


@pytest.mark.asyncio
async def test_run_analysis_stage_fails_the_stage_when_llm_output_never_validates(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    agent_runs = [_completed_run("news", "BULLISH"), _completed_run("tech", "BULLISH"),
                  _completed_run("macro", "NEUTRAL"), _not_implemented_run("flow")]
    _patch_specialists(monkeypatch, agent_runs)
    # ClaudeProvider already exhausted its one FR-1120 repair retry internally
    # and gives up: guarded.ok is True but structured_output is None.
    _patch_director_llm(monkeypatch, guarded_ok=True, structured_output=None)

    result = await run_analysis_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "ANALYSIS")
    )).scalar_one()
    assert stage.status == "FAILED"


@pytest.mark.asyncio
async def test_run_analysis_stage_persists_synthesis_and_completes_the_stage_on_success(db_session, monkeypatch):
    run = await create_run(db_session, symbol="NVDA", source="manual")
    agent_runs = [
        _completed_run("news", "BULLISH", evidence_ids=["ev-news-1"]),
        _completed_run("tech", "BULLISH", evidence_ids=["ev-tech-1"]),
        _completed_run("macro", "NEUTRAL"),
        _not_implemented_run("flow"),
    ]
    _patch_specialists(monkeypatch, agent_runs)
    _patch_director_llm(monkeypatch, guarded_ok=True, structured_output={
        "stance": "BULLISH", "confidence": 80,
        "key_evidence_ids": ["ev-news-1", "ev-hallucinated"],
        "key_conflicts": ["macro specialist stayed neutral"],
        "summary": "News and tech both bullish; macro neutral.",
    })

    result = await run_analysis_stage(db_session, run.id, "NVDA")

    assert result.ok is True
    assert result.synthesis.director_id == DIRECTOR_ID
    assert result.synthesis.stance == "BULLISH"
    assert result.synthesis.confidence == 80
    assert result.synthesis.agreement_pct == round(100 * 2 / 3)
    assert result.synthesis.key_evidence_ids == ["ev-news-1"]  # hallucinated id dropped
    assert sum(c["weight_pct"] for c in result.synthesis.member_contributions) == 100

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "ANALYSIS")
    )).scalar_one()
    assert stage.status == "COMPLETED"
    assert stage.payload_ref == result.synthesis.id

    persisted = (await db_session.execute(
        select(DirectorSynthesis).where(DirectorSynthesis.run_id == run.id)
    )).scalar_one()
    assert persisted.summary == "News and tech both bullish; macro neutral."


@pytest.mark.asyncio
async def test_run_analysis_stage_fails_the_stage_when_synthesis_persistence_raises_unexpectedly(
    db_session, monkeypatch
):
    # Security-review finding: the real Claude call already succeeded and was
    # billed by this point. If persisting the DirectorSynthesis row then
    # raises (DB failure), the stage must not be left stuck in RUNNING
    # forever with no path to FAILED — same "money already spent, don't lose
    # the failure" precedent as ClaudeProvider's _estimate_cost_or_zero fix.
    run = await create_run(db_session, symbol="NVDA", source="manual")
    run_id = run.id  # captured before the rollback below expires `run`
    agent_runs = [_completed_run("news", "BULLISH"), _completed_run("tech", "BULLISH"),
                  _completed_run("macro", "NEUTRAL"), _not_implemented_run("flow")]
    _patch_specialists(monkeypatch, agent_runs)
    _patch_director_llm(monkeypatch, guarded_ok=True, structured_output={
        "stance": "BULLISH", "confidence": 80, "key_evidence_ids": [], "key_conflicts": [], "summary": "s",
    })

    original_commit = db_session.commit
    call_count = {"n": 0}

    async def flaky_commit():
        call_count["n"] += 1
        if call_count["n"] == 2:  # 1st commit is advance_stage(RUNNING); 2nd is the synthesis persist
            raise RuntimeError("simulated DB failure persisting synthesis")
        return await original_commit()

    monkeypatch.setattr(db_session, "commit", flaky_commit)

    result = await run_analysis_stage(db_session, run_id, "NVDA")

    assert result.ok is False
    assert "persist" in result.failure_reason.lower()

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run_id, PipelineStage.stage == "ANALYSIS")
    )).scalar_one()
    assert stage.status == "FAILED"


@pytest.mark.asyncio
async def test_run_analysis_stage_uses_a_director_specific_purpose_label(db_session, monkeypatch):
    # Code-review finding (APEXTR-INFRA-035): llm_spend has no agent_id
    # column, so purpose is the only way to break Analyst vs. Research
    # Director spend apart in the cost ledger -- they must not share one.
    from app.agents.providers.budget_guard import GuardedGenerateResult

    run = await create_run(db_session, symbol="NVDA", source="manual")
    agent_runs = [_completed_run("news", "BULLISH"), _completed_run("tech", "BULLISH"),
                  _completed_run("macro", "NEUTRAL"), _not_implemented_run("flow")]
    _patch_specialists(monkeypatch, agent_runs)
    captured = {}

    async def capturing_call_with_budget_guard(session, provider, **kwargs):
        captured["purpose"] = kwargs.get("purpose")
        return GuardedGenerateResult(ok=False, result=None, reason="stop here")

    monkeypatch.setattr(
        "app.agents.directors.analyst_director.call_with_budget_guard", capturing_call_with_budget_guard
    )

    await run_analysis_stage(db_session, run.id, "NVDA")

    assert captured["purpose"] == "analyst_director_synthesis"


@pytest.mark.asyncio
async def test_run_analysis_stage_fails_the_stage_when_director_llm_call_raises_unexpectedly(
    db_session, monkeypatch
):
    # Same principle as above, one layer earlier: budget_guard's own
    # record_actual() call sits outside its provider try/except (a known,
    # pre-existing gap in app/cost/service.py, out of scope to fix here) and
    # could raise after the real call already succeeded. That must also fail
    # the stage, not propagate uncaught and strand it in RUNNING.
    run = await create_run(db_session, symbol="NVDA", source="manual")
    agent_runs = [_completed_run("news", "BULLISH"), _completed_run("tech", "BULLISH"),
                  _completed_run("macro", "NEUTRAL"), _not_implemented_run("flow")]
    _patch_specialists(monkeypatch, agent_runs)

    async def raising_call_with_budget_guard(session, provider, **kwargs):
        raise RuntimeError("simulated record_actual failure after a successful, billed call")

    monkeypatch.setattr(
        "app.agents.directors.analyst_director.call_with_budget_guard", raising_call_with_budget_guard
    )

    result = await run_analysis_stage(db_session, run.id, "NVDA")

    assert result.ok is False
    assert "director llm call" in result.failure_reason.lower()

    stage = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "ANALYSIS")
    )).scalar_one()
    assert stage.status == "FAILED"
