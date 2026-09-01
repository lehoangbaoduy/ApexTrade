"""Pipeline REST/WS request-response shapes. Spec: APEXTR-INFRA-011."""
import uuid
from datetime import datetime

from pydantic import BaseModel, Field

# Mirrors app/market/router.py's SYMBOL_PATH_PATTERN — equity ticker shape
# only, validated at this boundary too since this is a different entry point.
SYMBOL_PATTERN = r"^[A-Za-z]{1,6}(\.[A-Za-z]{1,2})?$"


class CreateRunRequest(BaseModel):
    symbol: str = Field(pattern=SYMBOL_PATTERN, min_length=1, max_length=10)


class PipelineStageResponse(BaseModel):
    stage: str
    status: str
    detail: str | None
    payload_ref: uuid.UUID | None
    started_at: datetime | None
    completed_at: datetime | None


class CioRecommendationResponse(BaseModel):
    id: uuid.UUID
    decision: str
    instrument: str | None
    candidate: dict | None
    confidence: int
    thesis: str
    director_contributions: list[dict]
    supporting_evidence_ids: list[str]
    contradicting_evidence_ids: list[str]
    risk_summary: dict | None
    invalidation_conditions: list[str]
    exit_triggers: list[str]
    # PRD D53: only a full five-stage committee produces an actionable
    # recommendation — Phase 1 always sends actionable=False here. The
    # frontend must render this honestly, never implying a real trade call.
    actionable: bool
    stage_coverage: dict[str, str]
    generated_at: datetime
    valid_until: datetime | None


class AgentRunResponse(BaseModel):
    id: uuid.UUID
    agent_id: str
    status: str
    output: dict | None
    tokens_in: int | None
    tokens_out: int | None
    latency_ms: float | None
    model: str | None
    created_at: datetime
    updated_at: datetime


class DirectorSynthesisResponse(BaseModel):
    id: uuid.UUID
    director_id: str
    stance: str
    confidence: int
    agreement_pct: int
    member_contributions: list[dict]
    key_evidence_ids: list[str]
    key_conflicts: list[str]
    summary: str
    created_at: datetime
    updated_at: datetime


class PipelineRunResponse(BaseModel):
    id: uuid.UUID
    symbol: str
    source: str
    status: str
    config_revision: int
    market_snapshot_id: uuid.UUID | None
    joined_run_id: uuid.UUID | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    stages: list[PipelineStageResponse]
    # None until the CIO_REVIEW stage has actually completed and produced
    # one (M6) — never a placeholder/fabricated recommendation.
    cio_recommendation: CioRecommendationResponse | None
    # APEXTR-INFRA-036: every specialist/Director row produced for this run
    # so far — empty lists before ANALYSIS completes, not an error.
    agent_runs: list[AgentRunResponse]
    director_syntheses: list[DirectorSynthesisResponse]


class PipelineRunSummaryResponse(BaseModel):
    id: uuid.UUID
    symbol: str
    source: str
    status: str
    created_at: datetime


class PipelineRunListResponse(BaseModel):
    runs: list[PipelineRunSummaryResponse]
