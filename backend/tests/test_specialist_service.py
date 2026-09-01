"""Analyst division orchestration — writes agent_runs. Spec: APEXTR-INFRA-016."""
import uuid
from decimal import Decimal

import pytest

from app.agents.providers.base import LLMResult
from app.agents.specialists.service import run_analyst_division
from app.pipeline.models import AgentRun, PipelineRun


async def _make_run(db_session, symbol="AAPL"):
    from datetime import UTC, datetime
    run = PipelineRun(
        id=uuid.uuid4(), symbol=symbol, source="manual", status="QUEUED", config_revision=1,
        created_at=datetime.now(UTC), updated_at=datetime.now(UTC),
    )
    db_session.add(run)
    await db_session.flush()
    return run


def _llm_result(structured_output):
    return LLMResult(
        structured_output=structured_output, tokens_in=10, tokens_out=20, cache_tokens=0,
        latency_ms=123.0, estimated_cost_usd=Decimal("0"), provider_request_id=None, model="qwen3:8b-q4_K_M",
    )


def _valid_output(agent_id, symbol, run_id):
    return {
        "agent_id": agent_id, "symbol": symbol, "run_id": str(run_id),
        "signal": 0.5, "rating": "BULLISH", "confidence": 60, "summary": "ok",
        "evidence": [], "contradictions": [], "outputs": [], "fresh_until": None,
    }


@pytest.mark.asyncio
async def test_run_analyst_division_writes_completed_rows_for_all_active_specialists(db_session, monkeypatch):
    run = await _make_run(db_session)

    async def fake_gather(symbol):
        return {"some": "context"}

    async def fake_generate(self, agent_id, model, system_prompt, context, output_schema, purpose):
        return _llm_result(_valid_output(agent_id, run.symbol, run.id))

    monkeypatch.setattr("app.agents.specialists.service.gather_news_context", fake_gather)
    monkeypatch.setattr("app.agents.specialists.service.gather_tech_context", fake_gather)
    monkeypatch.setattr("app.agents.specialists.service.gather_macro_context", fake_gather)
    monkeypatch.setattr("app.agents.specialists.service.OllamaProvider.generate", fake_generate)

    agent_runs = await run_analyst_division(db_session, run.id, run.symbol)

    by_id = {r.agent_id: r for r in agent_runs}
    assert by_id["news"].status == "COMPLETED"
    assert by_id["tech"].status == "COMPLETED"
    assert by_id["macro"].status == "COMPLETED"
    assert by_id["news"].output["rating"] == "BULLISH"
    assert by_id["news"].tokens_in == 10


@pytest.mark.asyncio
async def test_run_analyst_division_writes_flow_as_not_implemented(db_session, monkeypatch):
    run = await _make_run(db_session)

    async def fake_gather(symbol):
        return {"some": "context"}

    async def fake_generate(self, agent_id, model, system_prompt, context, output_schema, purpose):
        return _llm_result(_valid_output(agent_id, run.symbol, run.id))

    monkeypatch.setattr("app.agents.specialists.service.gather_news_context", fake_gather)
    monkeypatch.setattr("app.agents.specialists.service.gather_tech_context", fake_gather)
    monkeypatch.setattr("app.agents.specialists.service.gather_macro_context", fake_gather)
    monkeypatch.setattr("app.agents.specialists.service.OllamaProvider.generate", fake_generate)

    agent_runs = await run_analyst_division(db_session, run.id, run.symbol)

    flow_run = next(r for r in agent_runs if r.agent_id == "flow")
    assert flow_run.status == "NOT_IMPLEMENTED"
    assert flow_run.output is None


@pytest.mark.asyncio
async def test_run_analyst_division_marks_failed_when_data_source_is_degraded(db_session, monkeypatch):
    run = await _make_run(db_session)

    async def fake_gather_none(symbol):
        return None

    async def fake_generate(self, agent_id, model, system_prompt, context, output_schema, purpose):
        raise AssertionError("must not call the LLM when evidence is unavailable")

    monkeypatch.setattr("app.agents.specialists.service.gather_news_context", fake_gather_none)
    monkeypatch.setattr("app.agents.specialists.service.gather_tech_context", fake_gather_none)
    monkeypatch.setattr("app.agents.specialists.service.gather_macro_context", fake_gather_none)
    monkeypatch.setattr("app.agents.specialists.service.OllamaProvider.generate", fake_generate)

    agent_runs = await run_analyst_division(db_session, run.id, run.symbol)

    by_id = {r.agent_id: r for r in agent_runs}
    assert by_id["news"].status == "FAILED"
    assert by_id["news"].output is not None
    assert "error" in by_id["news"].output


@pytest.mark.asyncio
async def test_run_analyst_division_marks_failed_when_llm_never_produces_valid_output(db_session, monkeypatch):
    run = await _make_run(db_session)

    async def fake_gather(symbol):
        return {"some": "context"}

    async def fake_generate_none(self, agent_id, model, system_prompt, context, output_schema, purpose):
        return _llm_result(None)

    monkeypatch.setattr("app.agents.specialists.service.gather_news_context", fake_gather)
    monkeypatch.setattr("app.agents.specialists.service.gather_tech_context", fake_gather)
    monkeypatch.setattr("app.agents.specialists.service.gather_macro_context", fake_gather)
    monkeypatch.setattr("app.agents.specialists.service.OllamaProvider.generate", fake_generate_none)

    agent_runs = await run_analyst_division(db_session, run.id, run.symbol)

    by_id = {r.agent_id: r for r in agent_runs}
    assert by_id["tech"].status == "FAILED"
    assert by_id["tech"].output is None
