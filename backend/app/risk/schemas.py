"""Risk REST request/response shapes — Engineering Handoff §6.8. Spec: APEXTR-INFRA-043."""
import uuid
from datetime import datetime

from pydantic import BaseModel, Field

# Mirrors app/market/router.py's SYMBOL_PATH_PATTERN / app/pipeline/schemas.py's
# SYMBOL_PATTERN — equity ticker shape, validated at this boundary.
SYMBOL_PATTERN = r"^[A-Za-z]{1,6}(\.[A-Za-z]{1,2})?$"


class CircuitBreakerStatusResponse(BaseModel):
    status: str
    reason: str | None
    since: datetime | None


class CircuitBreakerEventResponse(BaseModel):
    id: uuid.UUID
    event_type: str
    reason: str
    triggered_by_run_id: uuid.UUID | None
    cleared_by_user_id: uuid.UUID | None
    created_at: datetime


class CircuitBreakerHistoryResponse(CircuitBreakerStatusResponse):
    events: list[CircuitBreakerEventResponse]


class ClearCircuitBreakerRequest(BaseModel):
    # PRD §17.7: "Human clear remains required and must capture a reason."
    reason: str = Field(min_length=1, max_length=500)


class RiskEnvelopeSummaryResponse(BaseModel):
    run_id: uuid.UUID
    symbol: str
    status: str
    max_position_pct_nav: float | None
    max_loss_pct_nav: float | None
    max_contracts: int | None
    allowed_strategy_classes: list
    prohibited_actions: list
    required_exit_conditions: list
    risk_flags: list
    dis_before: float | None
    dis_min_after: float | None
    var_before_pct_nav: float | None
    var_max_after_pct_nav: float | None
    created_at: datetime


class ComplianceSummaryResponse(BaseModel):
    passed: bool
    rules: list[dict]
    checked_at: datetime


class RiskSnapshotResponse(BaseModel):
    symbol: str
    risk_policy: dict
    circuit_breaker: CircuitBreakerStatusResponse
    latest_envelope: RiskEnvelopeSummaryResponse | None
    latest_compliance: ComplianceSummaryResponse | None


class DisResponse(BaseModel):
    # Real since Phase 4 M2 (APEXTR-INFRA-047) -- app/risk/dis.py's
    # compute_dis() result over the real M1 ledger's open positions.
    # status: "OK" | "INCOMPLETE" | "NO_POSITIONS". reason is populated
    # only for "INCOMPLETE" (insufficient real correlation history) -- never
    # a fabricated score in place of an honest reason (NFR-0001).
    status: str
    dis: float | None
    reason: str | None


class VarResponse(BaseModel):
    # Real since Phase 4 M2 (APEXTR-INFRA-047) -- app/risk/var.py's
    # compute_var_95() result over the same real snapshot DisResponse uses.
    status: str
    var_pct_nav: float | None
    reason: str | None


class RiskReportRequest(BaseModel):
    symbol: str = Field(pattern=SYMBOL_PATTERN, min_length=1, max_length=10)


class RiskReportResponse(BaseModel):
    symbol: str
    generated_at: datetime
    risk_policy: dict
    circuit_breaker: CircuitBreakerHistoryResponse
    latest_envelope: RiskEnvelopeSummaryResponse | None
    latest_compliance: ComplianceSummaryResponse | None
