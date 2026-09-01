"""Risk division orchestration — writes agent_runs for pos_risk/event_risk/
port_risk/corr_shield_ag (ACTIVE, Phase 4 M2 flip — APEXTR-INFRA-047) and
opts_risk (PAUSED). Mirrors test_specialist_research_service.py's
run_research_division tests. port_risk/corr_shield_ag's gather_context
needs the session (real ledger read), unlike pos_risk/event_risk which
only read external market-data providers — _gather_risk_context's dispatch
threads session to all four, but only the two portfolio-level specialists
actually use it.
"""
import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from app.agents.providers.base import LLMResult
from app.agents.specialists.service import run_risk_division
from app.pipeline.models import PipelineRun


async def _make_run(db_session, symbol="AAPL"):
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


def _valid_output(agent_id, symbol, run_id, rating):
    return {
        "agent_id": agent_id, "symbol": symbol, "run_id": str(run_id),
        "signal": 0.0, "rating": rating, "confidence": 60, "summary": "ok",
        "evidence": [], "contradictions": [], "outputs": [], "fresh_until": None,
    }


def _patch_all_active_gathers(monkeypatch, *, port_risk_result="context", corr_shield_result="context"):
    async def fake_gather(symbol):
        return {"some": "context"}

    async def fake_gather_session(session, symbol):
        return {"some": port_risk_result} if port_risk_result != "none" else None

    async def fake_gather_corr(session, symbol):
        return {"some": corr_shield_result} if corr_shield_result != "none" else None

    monkeypatch.setattr("app.agents.specialists.service.gather_pos_risk_context", fake_gather)
    monkeypatch.setattr("app.agents.specialists.service.gather_event_risk_context", fake_gather)
    monkeypatch.setattr("app.agents.specialists.service.gather_port_risk_context", fake_gather_session)
    monkeypatch.setattr("app.agents.specialists.service.gather_corr_shield_context", fake_gather_corr)


@pytest.mark.asyncio
async def test_run_risk_division_writes_completed_rows_for_all_four_active_specialists(db_session, monkeypatch):
    run = await _make_run(db_session)
    _patch_all_active_gathers(monkeypatch)

    async def fake_generate(self, agent_id, model, system_prompt, context, output_schema, purpose):
        return _llm_result(_valid_output(agent_id, run.symbol, run.id, "BULLISH"))

    monkeypatch.setattr("app.agents.specialists.service.OllamaProvider.generate", fake_generate)

    agent_runs = await run_risk_division(db_session, run.id, run.symbol)

    by_id = {r.agent_id: r for r in agent_runs}
    for agent_id in ("pos_risk", "event_risk", "port_risk", "corr_shield_ag"):
        assert by_id[agent_id].status == "COMPLETED"


@pytest.mark.asyncio
async def test_run_risk_division_writes_paused_seat_as_not_implemented(db_session, monkeypatch):
    run = await _make_run(db_session)
    _patch_all_active_gathers(monkeypatch)

    async def fake_generate(self, agent_id, model, system_prompt, context, output_schema, purpose):
        return _llm_result(_valid_output(agent_id, run.symbol, run.id, "BULLISH"))

    monkeypatch.setattr("app.agents.specialists.service.OllamaProvider.generate", fake_generate)

    agent_runs = await run_risk_division(db_session, run.id, run.symbol)

    by_id = {r.agent_id: r for r in agent_runs}
    assert by_id["opts_risk"].status == "NOT_IMPLEMENTED"
    assert by_id["opts_risk"].output is None


@pytest.mark.asyncio
async def test_run_risk_division_marks_failed_when_data_source_is_degraded(db_session, monkeypatch):
    run = await _make_run(db_session)

    async def fake_gather_none(symbol):
        return None

    async def fake_gather_session_none(session, symbol):
        return None

    async def fake_generate_should_not_be_called(self, agent_id, model, system_prompt, context, output_schema, purpose):
        raise AssertionError("must not call the LLM when evidence is unavailable")

    monkeypatch.setattr("app.agents.specialists.service.gather_pos_risk_context", fake_gather_none)
    monkeypatch.setattr("app.agents.specialists.service.gather_event_risk_context", fake_gather_none)
    monkeypatch.setattr("app.agents.specialists.service.gather_port_risk_context", fake_gather_session_none)
    monkeypatch.setattr("app.agents.specialists.service.gather_corr_shield_context", fake_gather_session_none)
    monkeypatch.setattr("app.agents.specialists.service.OllamaProvider.generate", fake_generate_should_not_be_called)

    agent_runs = await run_risk_division(db_session, run.id, run.symbol)

    by_id = {r.agent_id: r for r in agent_runs}
    for agent_id in ("pos_risk", "event_risk", "port_risk", "corr_shield_ag"):
        assert by_id[agent_id].status == "FAILED"
