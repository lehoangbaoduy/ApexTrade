"""Research division orchestration — writes agent_runs for bull_researcher/
bear_researcher. Mirrors test_specialist_service.py's run_analyst_division
tests. Spec: APEXTR-INFRA-034."""
import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from app.agents.providers.base import LLMResult
from app.agents.specialists.service import run_research_division
from app.pipeline.models import DirectorSynthesis, PipelineRun


async def _make_run(db_session, symbol="AAPL"):
    run = PipelineRun(
        id=uuid.uuid4(), symbol=symbol, source="manual", status="QUEUED", config_revision=1,
        created_at=datetime.now(UTC), updated_at=datetime.now(UTC),
    )
    db_session.add(run)
    await db_session.flush()
    return run


def _analyst_synthesis():
    now = datetime.now(UTC)
    return DirectorSynthesis(
        id=uuid.uuid4(), run_id=uuid.uuid4(), director_id="analyst_dir",
        stance="BULLISH", confidence=70, agreement_pct=100,
        member_contributions=[], key_evidence_ids=["ev-1"], key_conflicts=[],
        summary="s", created_at=now, updated_at=now,
    )


def _llm_result(structured_output):
    return LLMResult(
        structured_output=structured_output, tokens_in=10, tokens_out=20, cache_tokens=0,
        latency_ms=123.0, estimated_cost_usd=Decimal("0"), provider_request_id=None, model="qwen3:8b-q4_K_M",
    )


def _valid_output(agent_id, symbol, run_id, rating):
    return {
        "agent_id": agent_id, "symbol": symbol, "run_id": str(run_id),
        "signal": 0.5, "rating": rating, "confidence": 60, "summary": "ok",
        "evidence": [], "contradictions": [], "outputs": [], "fresh_until": None,
    }


@pytest.mark.asyncio
async def test_run_research_division_writes_completed_rows_for_both_researchers(db_session, monkeypatch):
    run = await _make_run(db_session)
    synthesis = _analyst_synthesis()

    async def fake_gather(analyst_synthesis):
        return {"some": "context"}

    async def fake_generate(self, agent_id, model, system_prompt, context, output_schema, purpose):
        rating = "BULLISH" if agent_id == "bull_researcher" else "BEARISH"
        return _llm_result(_valid_output(agent_id, run.symbol, run.id, rating))

    monkeypatch.setattr("app.agents.specialists.service.gather_bull_researcher_context", fake_gather)
    monkeypatch.setattr("app.agents.specialists.service.gather_bear_researcher_context", fake_gather)
    monkeypatch.setattr("app.agents.specialists.service.OllamaProvider.generate", fake_generate)

    agent_runs = await run_research_division(db_session, run.id, synthesis)

    by_id = {r.agent_id: r for r in agent_runs}
    assert by_id["bull_researcher"].status == "COMPLETED"
    assert by_id["bull_researcher"].output["rating"] == "BULLISH"
    assert by_id["bear_researcher"].status == "COMPLETED"
    assert by_id["bear_researcher"].output["rating"] == "BEARISH"


@pytest.mark.asyncio
async def test_run_research_division_marks_failed_when_no_analyst_synthesis_to_argue_from(db_session, monkeypatch):
    run = await _make_run(db_session)

    async def fake_generate_should_not_be_called(self, agent_id, model, system_prompt, context, output_schema, purpose):
        raise AssertionError("must not call the LLM with no Analyst synthesis to argue from")

    monkeypatch.setattr("app.agents.specialists.service.OllamaProvider.generate", fake_generate_should_not_be_called)

    agent_runs = await run_research_division(db_session, run.id, None)

    by_id = {r.agent_id: r for r in agent_runs}
    assert by_id["bull_researcher"].status == "FAILED"
    assert by_id["bear_researcher"].status == "FAILED"
    assert "no analyst synthesis" in by_id["bull_researcher"].output["error"].lower()


@pytest.mark.asyncio
async def test_run_research_division_marks_failed_with_a_distinct_reason_when_synthesis_has_no_evidence(
    db_session, monkeypatch
):
    # A synthesis can exist but end up with zero surviving key_evidence_ids
    # (test_analyst_director.py's test_filter_evidence_ids_returns_empty_
    # list_when_nothing_survives_filtering documents this as an accepted
    # honest outcome, not a bug) — that failure reason is distinct from
    # "no synthesis at all" and must not be reported identically.
    run = await _make_run(db_session)
    synthesis = _analyst_synthesis()
    synthesis.key_evidence_ids = []

    async def fake_generate_should_not_be_called(self, agent_id, model, system_prompt, context, output_schema, purpose):
        raise AssertionError("must not call the LLM with no evidence to cite")

    monkeypatch.setattr("app.agents.specialists.service.OllamaProvider.generate", fake_generate_should_not_be_called)

    agent_runs = await run_research_division(db_session, run.id, synthesis)

    by_id = {r.agent_id: r for r in agent_runs}
    assert by_id["bull_researcher"].status == "FAILED"
    assert by_id["bear_researcher"].status == "FAILED"
    assert "no evidence" in by_id["bull_researcher"].output["error"].lower()
    assert "no analyst synthesis" not in by_id["bull_researcher"].output["error"].lower()
