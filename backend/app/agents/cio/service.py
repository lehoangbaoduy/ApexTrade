"""Minimal CIO — PRD §12.5/D53. Spec: APEXTR-INFRA-022 / APEXTR-INFRA-035 /
APEXTR-INFRA-040.

Owns the CIO_REVIEW PipelineStage transition (QUEUED -> RUNNING ->
COMPLETED/FAILED), mirroring the Analyst Director's ownership of ANALYSIS.

As of Phase 3 M4, this CIO requires the Analyst, Research, and Risk
Director syntheses (Trading Director still doesn't exist until Phase 4) —
fails the stage honestly, the same way it already does for a missing
Analyst synthesis, if any is absent. It additionally requires the
companion RiskEnvelope row to exist alongside risk_dir's synthesis
(risk_director.py always persists both in the same commit — a synthesis
with no envelope is a data-inconsistency case, not a realistic one, but
this stage fails closed on it rather than silently emitting a null
risk_summary). Per PRD D53, only a full five-stage committee produces an
actionable recommendation, so decision/instrument/candidate/actionable are
hardcoded here, never asked of the LLM: CIOLLMOutput has no field for any
of them — this holds regardless of RiskEnvelope.status, per §11.8's "Risk
veto ... cannot be diluted by weight": a VETO'd run must never look
actionable just because the LLM call still runs and returns a stance.
risk_summary is populated directly from the real RiskEnvelope row, never
computed or asked of the LLM — its dis_before/dis_min_after/
var_before_pct_nav/var_max_after_pct_nav stay whatever risk_director.py
already persisted (null in Phase 3; no fabrication here either).
supporting_evidence_ids/contradicting_evidence_ids returned by the LLM are
filtered against the pooled key_evidence_ids from every Director synthesis
present, not re-derived from AgentRun rows — an id every Director dropped
can't resurface here.
"""
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.directors.analyst_director import DIRECTOR_ID
from app.agents.directors.research_director import DIRECTOR_ID as RESEARCH_DIRECTOR_ID
from app.agents.directors.risk_director import DIRECTOR_ID as RISK_DIRECTOR_ID
from app.agents.directors.synthesis_helpers import normalize_weights
from app.agents.prompts import cio as cio_prompt
from app.agents.providers.budget_guard import call_with_budget_guard
from app.agents.providers.claude_provider import ClaudeProvider
from app.agents.schemas import CIOLLMOutput
from app.core.settings import get_settings
from app.pipeline.models import CioRecommendation, DirectorSynthesis, PipelineStage
from app.pipeline.service import advance_stage
from app.risk.models import RiskEnvelope

CIO_ID = "cio"

# Conservative estimates pending real usage data (revisited in M9's cost
# governance verification). Sized for three compact director_syntheses
# (Analyst + Research + Risk, as of APEXTR-INFRA-040) plus the system
# prompt.
_ESTIMATED_TOKENS_IN = 3200
_ESTIMATED_TOKENS_OUT = 500


@dataclass(frozen=True)
class CioStageResult:
    ok: bool
    recommendation: CioRecommendation | None
    failure_reason: str | None = None


def _filter_evidence_ids(candidate_ids: list[str], pool: list[str]) -> list[str]:
    pool_set = set(pool)
    return [eid for eid in candidate_ids if eid in pool_set]


def _build_director_contributions(syntheses: list[DirectorSynthesis]) -> list[dict[str, object]]:
    # Equal-weight split across however many of the eventual four Directors
    # exist this phase — mirrors §11.8's "contributions normalize across
    # valid Director syntheses" (n=1 today would give 100%; n=2 gives 50/50,
    # reusing the same largest-remainder helper the Directors themselves use
    # for specialist weighting).
    weights = normalize_weights([s.director_id for s in syntheses])
    return [{
        "director_id": s.director_id,
        "weight_pct": weights[s.director_id],
        "stance": s.stance,
        "confidence": s.confidence,
    } for s in syntheses]


def _build_stage_coverage(stages: list[PipelineStage]) -> dict[str, str]:
    return {s.stage: s.status for s in stages}


def _build_risk_summary(envelope: RiskEnvelope) -> dict[str, object]:
    # A direct, real mapping of the RiskEnvelope row -- nothing computed or
    # asked of the LLM here, including the DIS/VaR fields, which stay
    # whatever risk_director.py already persisted (real since Phase 4 M2).
    return {
        "status": envelope.status,
        "max_position_pct_nav": envelope.max_position_pct_nav,
        "max_loss_pct_nav": envelope.max_loss_pct_nav,
        "max_contracts": envelope.max_contracts,
        "allowed_strategy_classes": envelope.allowed_strategy_classes,
        "prohibited_actions": envelope.prohibited_actions,
        "required_exit_conditions": envelope.required_exit_conditions,
        "risk_flags": envelope.risk_flags,
        "dis_before": envelope.dis_before,
        "dis_min_after": envelope.dis_min_after,
        "var_before_pct_nav": envelope.var_before_pct_nav,
        "var_max_after_pct_nav": envelope.var_max_after_pct_nav,
    }


async def run_cio_stage(
    session: AsyncSession, run_id: uuid.UUID, symbol: str, user_id: uuid.UUID | None = None
) -> CioStageResult:
    running = await advance_stage(session, run_id, "CIO_REVIEW", "RUNNING")
    if not running.ok:
        return CioStageResult(ok=False, recommendation=None, failure_reason=running.reason)

    analyst_synthesis = (await session.execute(
        select(DirectorSynthesis).where(
            DirectorSynthesis.run_id == run_id, DirectorSynthesis.director_id == DIRECTOR_ID
        )
    )).scalar_one_or_none()
    if analyst_synthesis is None:
        reason = "No Analyst Director synthesis found for this run (ANALYSIS stage did not complete)"
        await advance_stage(session, run_id, "CIO_REVIEW", "FAILED", detail=reason)
        return CioStageResult(ok=False, recommendation=None, failure_reason=reason)

    research_synthesis = (await session.execute(
        select(DirectorSynthesis).where(
            DirectorSynthesis.run_id == run_id, DirectorSynthesis.director_id == RESEARCH_DIRECTOR_ID
        )
    )).scalar_one_or_none()
    if research_synthesis is None:
        reason = "No Research Director synthesis found for this run (RESEARCH_DEBATE stage did not complete)"
        await advance_stage(session, run_id, "CIO_REVIEW", "FAILED", detail=reason)
        return CioStageResult(ok=False, recommendation=None, failure_reason=reason)

    risk_synthesis = (await session.execute(
        select(DirectorSynthesis).where(
            DirectorSynthesis.run_id == run_id, DirectorSynthesis.director_id == RISK_DIRECTOR_ID
        )
    )).scalar_one_or_none()
    if risk_synthesis is None:
        reason = "No Risk Director synthesis found for this run (RISK_APPROVAL stage did not complete)"
        await advance_stage(session, run_id, "CIO_REVIEW", "FAILED", detail=reason)
        return CioStageResult(ok=False, recommendation=None, failure_reason=reason)

    risk_envelope = (await session.execute(
        select(RiskEnvelope).where(RiskEnvelope.run_id == run_id)
    )).scalar_one_or_none()
    if risk_envelope is None:
        reason = "Risk Director synthesis exists but no RiskEnvelope found for this run (data inconsistency)"
        await advance_stage(session, run_id, "CIO_REVIEW", "FAILED", detail=reason)
        return CioStageResult(ok=False, recommendation=None, failure_reason=reason)

    syntheses = [analyst_synthesis, research_synthesis, risk_synthesis]
    settings = get_settings()
    context = {
        "run_id": str(run_id), "symbol": symbol,
        "director_syntheses": {
            s.director_id: {
                "director_id": s.director_id, "stance": s.stance,
                "confidence": s.confidence, "agreement_pct": s.agreement_pct,
                "summary": s.summary, "key_conflicts": s.key_conflicts,
                "key_evidence_ids": s.key_evidence_ids,
            }
            for s in syntheses
        },
    }

    try:
        guarded = await call_with_budget_guard(
            session, ClaudeProvider(), agent_id=CIO_ID, model=settings.cio_model,
            system_prompt=cio_prompt.SYSTEM_PROMPT, context=context,
            output_schema=CIOLLMOutput, purpose="cio_recommendation",
            estimated_tokens_in=_ESTIMATED_TOKENS_IN, estimated_tokens_out=_ESTIMATED_TOKENS_OUT,
            user_id=user_id,
        )
    except Exception as exc:  # noqa: BLE001 — the real call may already be billed; the stage must not strand in RUNNING
        reason = f"CIO LLM call raised unexpectedly: {type(exc).__name__}: {exc}"
        await advance_stage(session, run_id, "CIO_REVIEW", "FAILED", detail=reason)
        return CioStageResult(ok=False, recommendation=None, failure_reason=reason)

    if not guarded.ok or guarded.result is None or guarded.result.structured_output is None:
        reason = f"CIO LLM call failed: {guarded.reason or 'no structured output after repair retry'}"
        await advance_stage(session, run_id, "CIO_REVIEW", "FAILED", detail=reason)
        return CioStageResult(ok=False, recommendation=None, failure_reason=reason)

    llm_output = guarded.result.structured_output
    pool = [eid for s in syntheses for eid in s.key_evidence_ids]
    supporting_evidence_ids = _filter_evidence_ids(llm_output.get("supporting_evidence_ids", []), pool)
    contradicting_evidence_ids = _filter_evidence_ids(llm_output.get("contradicting_evidence_ids", []), pool)
    director_contributions = _build_director_contributions(syntheses)

    stages = (await session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run_id)
    )).scalars().all()
    stage_coverage = _build_stage_coverage(list(stages))

    now = datetime.now(UTC)
    recommendation = CioRecommendation(
        id=uuid.uuid4(), run_id=run_id, symbol=symbol, decision="NO_TRADE",
        instrument=None, candidate=None, confidence=llm_output["confidence"], thesis=llm_output["thesis"],
        director_contributions=director_contributions,
        supporting_evidence_ids=supporting_evidence_ids, contradicting_evidence_ids=contradicting_evidence_ids,
        risk_summary=_build_risk_summary(risk_envelope), invalidation_conditions=[], exit_triggers=[],
        market_snapshot_id=None, actionable=False, stage_coverage=stage_coverage,
        generated_at=now, valid_until=None, created_at=now, updated_at=now,
    )
    try:
        session.add(recommendation)
        await session.commit()
        await session.refresh(recommendation)
    except Exception as exc:  # noqa: BLE001 — the real call already succeeded and was billed; the stage must not strand in RUNNING
        await session.rollback()
        reason = f"Failed to persist CIO recommendation: {type(exc).__name__}: {exc}"
        await advance_stage(session, run_id, "CIO_REVIEW", "FAILED", detail=reason)
        return CioStageResult(ok=False, recommendation=None, failure_reason=reason)

    await advance_stage(session, run_id, "CIO_REVIEW", "COMPLETED", payload_ref=recommendation.id)
    return CioStageResult(ok=True, recommendation=recommendation)
