"""Analyst division orchestration — writes agent_runs. Spec: APEXTR-INFRA-016.

Scope: proves specialists produce real, evidence-grounded persisted output
when invoked directly. Wiring this into PipelineStage transitions
(ANALYSIS: QUEUED -> RUNNING -> COMPLETED) is M6's Analyst Director's job —
the Director is what actually decides the stage is done.
"""
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.prompts import bear_researcher as bear_researcher_prompt
from app.agents.prompts import bull_researcher as bull_researcher_prompt
from app.agents.prompts import corr_shield_ag as corr_shield_ag_prompt
from app.agents.prompts import event_risk as event_risk_prompt
from app.agents.prompts import macro as macro_prompt
from app.agents.prompts import news as news_prompt
from app.agents.prompts import port_risk as port_risk_prompt
from app.agents.prompts import pos_risk as pos_risk_prompt
from app.agents.prompts import tech as tech_prompt
from app.agents.providers.ollama_provider import OllamaProvider
from app.agents.schemas import SpecialistOutput
from app.agents.specialists.bear_researcher import gather_context as gather_bear_researcher_context
from app.agents.specialists.bull_researcher import gather_context as gather_bull_researcher_context
from app.agents.specialists.corr_shield_ag import gather_context as gather_corr_shield_context
from app.agents.specialists.event_risk import gather_context as gather_event_risk_context
from app.agents.specialists.macro import gather_context as gather_macro_context
from app.agents.specialists.news import gather_context as gather_news_context
from app.agents.specialists.port_risk import gather_context as gather_port_risk_context
from app.agents.specialists.pos_risk import gather_context as gather_pos_risk_context
from app.agents.specialists.registry import RESEARCH_MODES, RISK_MODES, SPECIALIST_MODES
from app.agents.specialists.tech import gather_context as gather_tech_context
from app.core.settings import get_settings
from app.pipeline.models import AgentRun, DirectorSynthesis

_SYSTEM_PROMPTS = {
    "news": news_prompt.SYSTEM_PROMPT,
    "tech": tech_prompt.SYSTEM_PROMPT,
    "macro": macro_prompt.SYSTEM_PROMPT,
}

_RISK_SYSTEM_PROMPTS = {
    "pos_risk": pos_risk_prompt.SYSTEM_PROMPT,
    "event_risk": event_risk_prompt.SYSTEM_PROMPT,
    "port_risk": port_risk_prompt.SYSTEM_PROMPT,
    "corr_shield_ag": corr_shield_ag_prompt.SYSTEM_PROMPT,
}

_RESEARCH_SYSTEM_PROMPTS = {
    "bull_researcher": bull_researcher_prompt.SYSTEM_PROMPT,
    "bear_researcher": bear_researcher_prompt.SYSTEM_PROMPT,
}


async def _gather_context(agent_id: str, symbol: str) -> dict[str, Any] | None:
    # Dispatches by referencing the module-level names directly (rather than
    # a dict built at import time) so tests can monkeypatch
    # gather_news_context/gather_tech_context/gather_macro_context on this
    # module and have the replacement actually take effect.
    if agent_id == "news":
        return await gather_news_context(symbol)
    if agent_id == "tech":
        return await gather_tech_context(symbol)
    if agent_id == "macro":
        return await gather_macro_context(symbol)
    raise ValueError(f"no gather_context implementation for agent_id={agent_id!r}")


async def _run_one_specialist(agent_id: str, run_id: uuid.UUID, symbol: str, now: datetime) -> AgentRun:
    context_slice = await _gather_context(agent_id, symbol)
    if context_slice is None:
        return AgentRun(
            id=uuid.uuid4(), run_id=run_id, agent_id=agent_id, status="FAILED",
            output={"error": f"{agent_id} specialist's data source is unavailable"},
            created_at=now, updated_at=now,
        )

    context: dict[str, Any] = {"run_id": str(run_id), "symbol": symbol, "time": now.isoformat(), **context_slice}
    settings = get_settings()
    result = await OllamaProvider().generate(
        agent_id=agent_id, model=settings.ollama_specialist_model, system_prompt=_SYSTEM_PROMPTS[agent_id],
        context=context, output_schema=SpecialistOutput, purpose="specialist_analysis",
    )

    status = "COMPLETED" if result.structured_output is not None else "FAILED"
    return AgentRun(
        id=uuid.uuid4(), run_id=run_id, agent_id=agent_id, status=status, output=result.structured_output,
        tokens_in=result.tokens_in, tokens_out=result.tokens_out, latency_ms=result.latency_ms,
        model=result.model, created_at=now, updated_at=now,
    )


async def run_analyst_division(session: AsyncSession, run_id: uuid.UUID, symbol: str) -> list[AgentRun]:
    now = datetime.now(UTC)
    active_agent_ids = [agent_id for agent_id, mode in SPECIALIST_MODES.items() if mode == "ACTIVE"]

    agent_runs = [await _run_one_specialist(agent_id, run_id, symbol, now) for agent_id in active_agent_ids]

    for agent_id, mode in SPECIALIST_MODES.items():
        if mode != "ACTIVE":
            agent_runs.append(AgentRun(
                id=uuid.uuid4(), run_id=run_id, agent_id=agent_id, status="NOT_IMPLEMENTED",
                output=None, created_at=now, updated_at=now,
            ))

    for agent_run in agent_runs:
        session.add(agent_run)
    await session.commit()
    for agent_run in agent_runs:
        await session.refresh(agent_run)

    return agent_runs


async def _gather_research_context(agent_id: str, analyst_synthesis: DirectorSynthesis | None) -> dict[str, Any] | None:
    # Same reasoning as _gather_context above: dispatches by referencing the
    # module-level names directly so tests can monkeypatch
    # gather_bull_researcher_context/gather_bear_researcher_context here.
    if agent_id == "bull_researcher":
        return await gather_bull_researcher_context(analyst_synthesis)
    if agent_id == "bear_researcher":
        return await gather_bear_researcher_context(analyst_synthesis)
    raise ValueError(f"no gather_context implementation for agent_id={agent_id!r}")


async def _run_one_research_specialist(
    agent_id: str, run_id: uuid.UUID, analyst_synthesis: DirectorSynthesis | None, now: datetime
) -> AgentRun:
    context_slice = await _gather_research_context(agent_id, analyst_synthesis)
    if context_slice is None:
        # Two distinct fail-closed conditions collapse into "no context" at
        # gather_context's boundary (bull_researcher.py/bear_researcher.py's
        # own contract) — distinguish them again here, since conflating "no
        # synthesis ran yet" with "synthesis ran but had no evidence" would
        # mislead anyone reading agent_runs.output.error.
        if analyst_synthesis is None:
            reason = f"{agent_id} has no Analyst synthesis to argue from"
        else:
            reason = f"{agent_id}'s Analyst synthesis carries no evidence to cite"
        return AgentRun(
            id=uuid.uuid4(), run_id=run_id, agent_id=agent_id, status="FAILED",
            output={"error": reason},
            created_at=now, updated_at=now,
        )

    context: dict[str, Any] = {"run_id": str(run_id), "time": now.isoformat(), **context_slice}
    settings = get_settings()
    result = await OllamaProvider().generate(
        agent_id=agent_id, model=settings.ollama_specialist_model, system_prompt=_RESEARCH_SYSTEM_PROMPTS[agent_id],
        context=context, output_schema=SpecialistOutput, purpose="specialist_analysis",
    )

    status = "COMPLETED" if result.structured_output is not None else "FAILED"
    return AgentRun(
        id=uuid.uuid4(), run_id=run_id, agent_id=agent_id, status=status, output=result.structured_output,
        tokens_in=result.tokens_in, tokens_out=result.tokens_out, latency_ms=result.latency_ms,
        model=result.model, created_at=now, updated_at=now,
    )


async def run_research_division(
    session: AsyncSession, run_id: uuid.UUID, analyst_synthesis: DirectorSynthesis | None
) -> list[AgentRun]:
    now = datetime.now(UTC)
    active_agent_ids = [agent_id for agent_id, mode in RESEARCH_MODES.items() if mode == "ACTIVE"]

    agent_runs = [
        await _run_one_research_specialist(agent_id, run_id, analyst_synthesis, now)
        for agent_id in active_agent_ids
    ]

    for agent_run in agent_runs:
        session.add(agent_run)
    await session.commit()
    for agent_run in agent_runs:
        await session.refresh(agent_run)

    return agent_runs


async def _gather_risk_context(agent_id: str, session: AsyncSession, symbol: str) -> dict[str, Any] | None:
    # Same reasoning as _gather_context above: dispatches by referencing the
    # module-level names directly so tests can monkeypatch
    # gather_pos_risk_context/gather_event_risk_context/
    # gather_port_risk_context/gather_corr_shield_context here.
    # port_risk/corr_shield_ag need a real DB read (the M1 ledger), unlike
    # pos_risk/event_risk which only read external market-data providers —
    # hence the session parameter threaded through this dispatch.
    if agent_id == "pos_risk":
        return await gather_pos_risk_context(symbol)
    if agent_id == "event_risk":
        return await gather_event_risk_context(symbol)
    if agent_id == "port_risk":
        return await gather_port_risk_context(session, symbol)
    if agent_id == "corr_shield_ag":
        return await gather_corr_shield_context(session, symbol)
    raise ValueError(f"no gather_context implementation for agent_id={agent_id!r}")


async def _run_one_risk_specialist(
    agent_id: str, run_id: uuid.UUID, session: AsyncSession, symbol: str, now: datetime
) -> AgentRun:
    context_slice = await _gather_risk_context(agent_id, session, symbol)
    if context_slice is None:
        return AgentRun(
            id=uuid.uuid4(), run_id=run_id, agent_id=agent_id, status="FAILED",
            output={"error": f"{agent_id} specialist's data source is unavailable"},
            created_at=now, updated_at=now,
        )

    context: dict[str, Any] = {"run_id": str(run_id), "symbol": symbol, "time": now.isoformat(), **context_slice}
    settings = get_settings()
    result = await OllamaProvider().generate(
        agent_id=agent_id, model=settings.ollama_specialist_model, system_prompt=_RISK_SYSTEM_PROMPTS[agent_id],
        context=context, output_schema=SpecialistOutput, purpose="specialist_analysis",
    )

    status = "COMPLETED" if result.structured_output is not None else "FAILED"
    return AgentRun(
        id=uuid.uuid4(), run_id=run_id, agent_id=agent_id, status=status, output=result.structured_output,
        tokens_in=result.tokens_in, tokens_out=result.tokens_out, latency_ms=result.latency_ms,
        model=result.model, created_at=now, updated_at=now,
    )


async def run_risk_division(session: AsyncSession, run_id: uuid.UUID, symbol: str) -> list[AgentRun]:
    now = datetime.now(UTC)
    active_agent_ids = [agent_id for agent_id, mode in RISK_MODES.items() if mode == "ACTIVE"]

    agent_runs = [
        await _run_one_risk_specialist(agent_id, run_id, session, symbol, now) for agent_id in active_agent_ids
    ]

    for agent_id, mode in RISK_MODES.items():
        if mode != "ACTIVE":
            agent_runs.append(AgentRun(
                id=uuid.uuid4(), run_id=run_id, agent_id=agent_id, status="NOT_IMPLEMENTED",
                output=None, created_at=now, updated_at=now,
            ))

    for agent_run in agent_runs:
        session.add(agent_run)
    await session.commit()
    for agent_run in agent_runs:
        await session.refresh(agent_run)

    return agent_runs
