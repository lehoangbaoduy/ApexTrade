"""Pipeline REST endpoints — Engineering Handoff §6.5. Spec: APEXTR-INFRA-011."""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.db.base import get_session
from app.pipeline.models import AgentRun, CioRecommendation, DirectorSynthesis, PipelineRun, PipelineStage
from app.pipeline.schemas import (
    AgentRunResponse,
    CioRecommendationResponse,
    CreateRunRequest,
    DirectorSynthesisResponse,
    PipelineRunListResponse,
    PipelineRunResponse,
    PipelineRunSummaryResponse,
    PipelineStageResponse,
)
from app.pipeline.ondemand_gate import check_on_demand_gates
from app.pipeline.service import cancel_run, create_or_join_run, get_run, list_runs

router = APIRouter()


def _stage_response(stage: PipelineStage) -> PipelineStageResponse:
    return PipelineStageResponse(
        stage=stage.stage, status=stage.status, detail=stage.detail, payload_ref=stage.payload_ref,
        started_at=stage.started_at, completed_at=stage.completed_at,
    )


def _recommendation_response(rec: CioRecommendation) -> CioRecommendationResponse:
    return CioRecommendationResponse(
        id=rec.id, decision=rec.decision, instrument=rec.instrument, candidate=rec.candidate,
        confidence=rec.confidence, thesis=rec.thesis, director_contributions=rec.director_contributions,
        supporting_evidence_ids=rec.supporting_evidence_ids, contradicting_evidence_ids=rec.contradicting_evidence_ids,
        risk_summary=rec.risk_summary, invalidation_conditions=rec.invalidation_conditions,
        exit_triggers=rec.exit_triggers, actionable=rec.actionable, stage_coverage=rec.stage_coverage,
        generated_at=rec.generated_at, valid_until=rec.valid_until,
    )


def _agent_run_response(agent_run: AgentRun) -> AgentRunResponse:
    return AgentRunResponse(
        id=agent_run.id, agent_id=agent_run.agent_id, status=agent_run.status, output=agent_run.output,
        tokens_in=agent_run.tokens_in, tokens_out=agent_run.tokens_out, latency_ms=agent_run.latency_ms,
        model=agent_run.model, created_at=agent_run.created_at, updated_at=agent_run.updated_at,
    )


def _director_synthesis_response(synthesis: DirectorSynthesis) -> DirectorSynthesisResponse:
    return DirectorSynthesisResponse(
        id=synthesis.id, director_id=synthesis.director_id, stance=synthesis.stance,
        confidence=synthesis.confidence, agreement_pct=synthesis.agreement_pct,
        member_contributions=synthesis.member_contributions, key_evidence_ids=synthesis.key_evidence_ids,
        key_conflicts=synthesis.key_conflicts, summary=synthesis.summary,
        created_at=synthesis.created_at, updated_at=synthesis.updated_at,
    )


def _run_response(
    run: PipelineRun, stages: list[PipelineStage], recommendation: CioRecommendation | None = None,
    agent_runs: list[AgentRun] | None = None, director_syntheses: list[DirectorSynthesis] | None = None,
) -> PipelineRunResponse:
    return PipelineRunResponse(
        id=run.id, symbol=run.symbol, source=run.source, status=run.status,
        config_revision=run.config_revision, market_snapshot_id=run.market_snapshot_id,
        joined_run_id=run.joined_run_id, started_at=run.started_at, completed_at=run.completed_at,
        created_at=run.created_at, stages=[_stage_response(s) for s in stages],
        cio_recommendation=_recommendation_response(recommendation) if recommendation else None,
        agent_runs=[_agent_run_response(a) for a in (agent_runs or [])],
        director_syntheses=[_director_synthesis_response(s) for s in (director_syntheses or [])],
    )


@router.post("/api/pipeline/runs", response_model=PipelineRunResponse, status_code=status.HTTP_201_CREATED)
async def create_run_route(
    body: CreateRunRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> PipelineRunResponse:
    # source is always "manual" here regardless of what the client sends —
    # scheduled/event runs are created internally by future milestones'
    # service calls, never accepted from a request body.
    symbol = body.symbol.upper()

    # PRD §15.3/§15.5/§15.7: an explicit on-demand request bypasses cadence
    # but not rate limiting, the hard budget cap, or data availability.
    gate = await check_on_demand_gates(session, symbol=symbol, user_id=user.id)
    if not gate.ok:
        if "rate limit" in gate.reason:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, gate.reason)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, gate.reason)

    # create_or_join_run (PRD §15.4): a request within the coalescing window
    # that matches an existing fresh run joins it instead of spawning a
    # second Claude-charging run for the same analysis.
    result = await create_or_join_run(session, symbol=symbol, source="manual", user_id=user.id)
    detail = await get_run(session, result.run.id)
    assert detail is not None  # just inserted above; a None here would mean create_or_join_run itself is broken
    return _run_response(detail.run, detail.stages, detail.recommendation, detail.agent_runs, detail.director_syntheses)


@router.get("/api/pipeline/runs/{run_id}", response_model=PipelineRunResponse)
async def get_run_route(
    run_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> PipelineRunResponse:
    detail = await get_run(session, run_id)
    if detail is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "run not found")
    return _run_response(detail.run, detail.stages, detail.recommendation, detail.agent_runs, detail.director_syntheses)


@router.post("/api/pipeline/runs/{run_id}/cancel", response_model=PipelineRunResponse)
async def cancel_run_route(
    run_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> PipelineRunResponse:
    result = await cancel_run(session, run_id)
    if not result.ok:
        if result.reason == "run not found":
            raise HTTPException(status.HTTP_404_NOT_FOUND, result.reason)
        raise HTTPException(status.HTTP_409_CONFLICT, result.reason)
    detail = await get_run(session, run_id)
    assert detail is not None  # cancel_run just succeeded against this run_id
    return _run_response(detail.run, detail.stages, detail.recommendation, detail.agent_runs, detail.director_syntheses)


@router.get("/api/pipeline/runs", response_model=PipelineRunListResponse)
async def list_runs_route(
    symbol: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    # Org-wide visibility, not per-user: this is a single-organization tool
    # (see app/config_/models.py's singleton OrganizationConfig) where every
    # authenticated user is a fund operator, not a tenant with private data.
    # `user` below only gates authentication, matching the existing
    # app/cost/router.py budget-status endpoint's same pattern.
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> PipelineRunListResponse:
    runs = await list_runs(session, symbol=symbol.upper() if symbol else None, limit=limit)
    return PipelineRunListResponse(runs=[
        PipelineRunSummaryResponse(id=r.id, symbol=r.symbol, source=r.source, status=r.status, created_at=r.created_at)
        for r in runs
    ])
