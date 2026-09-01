"""Risk REST endpoints — Engineering Handoff §6.8. Spec: APEXTR-INFRA-043.

All six endpoints require auth via the existing get_current_user dependency
-- no new auth mechanism. GET /api/risk/dis and GET /api/risk/var return
real portfolio-level scores since Phase 4 M2 (APEXTR-INFRA-047), computed
from the real M1 ledger via the same shared portfolio_snapshot module
risk_director.py and the port_risk/corr_shield_ag specialists use -- never
two independently computed reads of the same real state. A degraded real
data source (a held position with no obtainable real price) or genuinely
insufficient correlation history still surfaces honestly via status/reason,
never as a fabricated number (NFR-0001).

POST /api/risk/circuit-breaker/clear returns 409 if the breaker is not
currently HALTED: clearing something that was never tripped isn't a
meaningful audit event and would just add clear-with-no-matching-trigger
noise to an otherwise trustworthy append-only log.
"""
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.config_.service import get_or_create_org_config
from app.db.base import get_session
from app.pipeline.models import AgentRun
from app.risk import circuit_breaker
from app.risk.models import CircuitBreakerEvent, RiskEnvelope
from app.risk.portfolio_snapshot import get_portfolio_dis_snapshot
from app.risk.schemas import (
    SYMBOL_PATTERN,
    CircuitBreakerEventResponse,
    CircuitBreakerHistoryResponse,
    CircuitBreakerStatusResponse,
    ClearCircuitBreakerRequest,
    ComplianceSummaryResponse,
    DisResponse,
    RiskEnvelopeSummaryResponse,
    RiskReportRequest,
    RiskReportResponse,
    RiskSnapshotResponse,
    VarResponse,
)
from app.risk.service import get_latest_compliance_run_for_symbol, get_latest_envelope_for_symbol
from app.risk.var import compute_var_95

_DATA_UNAVAILABLE_REASON = "A held position's real price data could not be retrieved"

router = APIRouter()

_EVENT_HISTORY_LIMIT = 50


def _breaker_status_response(breaker_status: circuit_breaker.BreakerStatus) -> CircuitBreakerStatusResponse:
    return CircuitBreakerStatusResponse(
        status=breaker_status.status, reason=breaker_status.reason, since=breaker_status.since
    )


def _envelope_response(envelope: RiskEnvelope | None) -> RiskEnvelopeSummaryResponse | None:
    if envelope is None:
        return None
    return RiskEnvelopeSummaryResponse(
        run_id=envelope.run_id, symbol=envelope.symbol, status=envelope.status,
        max_position_pct_nav=envelope.max_position_pct_nav, max_loss_pct_nav=envelope.max_loss_pct_nav,
        max_contracts=envelope.max_contracts, allowed_strategy_classes=envelope.allowed_strategy_classes,
        prohibited_actions=envelope.prohibited_actions, required_exit_conditions=envelope.required_exit_conditions,
        risk_flags=envelope.risk_flags, dis_before=envelope.dis_before, dis_min_after=envelope.dis_min_after,
        var_before_pct_nav=envelope.var_before_pct_nav, var_max_after_pct_nav=envelope.var_max_after_pct_nav,
        created_at=envelope.created_at,
    )


def _compliance_response(agent_run: AgentRun | None) -> ComplianceSummaryResponse | None:
    if agent_run is None:
        return None
    output = agent_run.output or {}
    return ComplianceSummaryResponse(
        passed=output.get("passed", False), rules=output.get("rules", []), checked_at=agent_run.created_at,
    )


async def _event_history(session: AsyncSession) -> list[CircuitBreakerEventResponse]:
    events = (await session.execute(
        select(CircuitBreakerEvent)
        .order_by(CircuitBreakerEvent.created_at.desc(), CircuitBreakerEvent.id.desc())
        .limit(_EVENT_HISTORY_LIMIT)
    )).scalars().all()
    return [
        CircuitBreakerEventResponse(
            id=e.id, event_type=e.event_type, reason=e.reason,
            triggered_by_run_id=e.triggered_by_run_id, cleared_by_user_id=e.cleared_by_user_id,
            created_at=e.created_at,
        )
        for e in events
    ]


@router.get("/api/risk/snapshot", response_model=RiskSnapshotResponse)
async def get_risk_snapshot(
    symbol: str = Query(..., pattern=SYMBOL_PATTERN),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> RiskSnapshotResponse:
    org_config = await get_or_create_org_config(session)
    breaker_status = await circuit_breaker.get_breaker_status(session)
    envelope = await get_latest_envelope_for_symbol(session, symbol)
    compliance_run = await get_latest_compliance_run_for_symbol(session, symbol)
    return RiskSnapshotResponse(
        symbol=symbol, risk_policy=org_config.risk_policy,
        circuit_breaker=_breaker_status_response(breaker_status),
        latest_envelope=_envelope_response(envelope),
        latest_compliance=_compliance_response(compliance_run),
    )


@router.get("/api/risk/circuit-breaker", response_model=CircuitBreakerHistoryResponse)
async def get_circuit_breaker_route(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> CircuitBreakerHistoryResponse:
    breaker_status = await circuit_breaker.get_breaker_status(session)
    events = await _event_history(session)
    return CircuitBreakerHistoryResponse(
        status=breaker_status.status, reason=breaker_status.reason, since=breaker_status.since, events=events,
    )


@router.post("/api/risk/circuit-breaker/clear", response_model=CircuitBreakerStatusResponse)
async def clear_circuit_breaker_route(
    body: ClearCircuitBreakerRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> CircuitBreakerStatusResponse:
    current = await circuit_breaker.get_breaker_status(session)
    if current.status != "HALTED":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Circuit breaker is not currently halted")
    await circuit_breaker.clear(session, reason=body.reason, user_id=user.id)
    new_status = await circuit_breaker.get_breaker_status(session)
    return _breaker_status_response(new_status)


@router.get("/api/risk/dis", response_model=DisResponse)
async def get_dis_route(
    user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session),
) -> DisResponse:
    snapshot = await get_portfolio_dis_snapshot(session)
    if snapshot is None:
        return DisResponse(status="DATA_UNAVAILABLE", dis=None, reason=_DATA_UNAVAILABLE_REASON)
    return DisResponse(status=snapshot["status"], dis=snapshot["dis"], reason=snapshot["reason"])


@router.get("/api/risk/var", response_model=VarResponse)
async def get_var_route(
    user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session),
) -> VarResponse:
    snapshot = await get_portfolio_dis_snapshot(session)
    if snapshot is None:
        return VarResponse(status="DATA_UNAVAILABLE", var_pct_nav=None, reason=_DATA_UNAVAILABLE_REASON)
    var_result = compute_var_95(
        exposures=snapshot["exposures"], returns_by_symbol=snapshot["returns_by_symbol"], nav=snapshot["nav"],
    )
    return VarResponse(status=var_result["status"], var_pct_nav=var_result["var_pct_nav"], reason=var_result["reason"])


@router.post("/api/reports/risk", response_model=RiskReportResponse)
async def post_risk_report_route(
    body: RiskReportRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> RiskReportResponse:
    org_config = await get_or_create_org_config(session)
    breaker_status = await circuit_breaker.get_breaker_status(session)
    events = await _event_history(session)
    envelope = await get_latest_envelope_for_symbol(session, body.symbol)
    compliance_run = await get_latest_compliance_run_for_symbol(session, body.symbol)
    return RiskReportResponse(
        symbol=body.symbol, generated_at=datetime.now(UTC), risk_policy=org_config.risk_policy,
        circuit_breaker=CircuitBreakerHistoryResponse(
            status=breaker_status.status, reason=breaker_status.reason, since=breaker_status.since, events=events,
        ),
        latest_envelope=_envelope_response(envelope),
        latest_compliance=_compliance_response(compliance_run),
    )
