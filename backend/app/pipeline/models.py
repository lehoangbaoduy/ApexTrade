"""Pipeline persistence tables — PRD §12.1/12.2/12.5/12.6. Spec: APEXTR-INFRA-009."""
import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PipelineRun(Base):
    """A single pipeline run, one row per attempt regardless of how many of
    the five visible stages (PRD D14) it reaches. Persists independently of
    the in-memory orchestration so a page reload always has ground truth."""

    __tablename__ = "pipeline_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    symbol: Mapped[str] = mapped_column(String(10), nullable=False)
    source: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    config_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    # Nullable in Phase 1: no MarketSnapshot mechanism exists yet — populated
    # for real once M5's specialists consume real market data (NFR-0001: no
    # fabricated UUID in the meantime).
    market_snapshot_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    joined_run_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("pipeline_runs.id"), nullable=True)
    # Nullable: scheduled/event-driven runs have no initiating user.
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PipelineStage(Base):
    """One row per visible stage (PRD D14: Analysis, Research Debate, Risk
    Approval, Trade Construction, CIO Review) per run — persisted
    independently so each stage's progress survives a reconnect."""

    __tablename__ = "pipeline_stages"
    __table_args__ = (UniqueConstraint("run_id", "stage", name="uq_pipeline_stages_run_id_stage"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("pipeline_runs.id"), nullable=False)
    stage: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    detail: Mapped[str | None] = mapped_column(String(500), nullable=True)
    payload_ref: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AgentRun(Base):
    """One row per specialist invocation within a run — PRD §12.1. Tracks
    real token usage even for Ollama specialists, which are never billed
    (PRD §15.8), purely for observability."""

    __tablename__ = "agent_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pipeline_runs.id"), nullable=False, index=True
    )
    agent_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    output: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    tokens_in: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_out: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    model: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DirectorSynthesis(Base):
    """One row per Director synthesis within a run — PRD §12.2."""

    __tablename__ = "director_syntheses"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pipeline_runs.id"), nullable=False, index=True
    )
    director_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    # String(30), not String(20): Risk Director's own vocabulary includes
    # "APPROVE_WITH_CONDITIONS" (23 chars) — this column has no DB-level
    # enum constraint, so any Director's stance string is legal here as
    # long as it fits. Widened from 20 in APEXTR-INFRA-039; a real
    # StringDataRightTruncationError surfaced this in testing.
    stance: Mapped[str] = mapped_column(String(30), nullable=False)
    confidence: Mapped[int] = mapped_column(Integer, nullable=False)
    agreement_pct: Mapped[int] = mapped_column(Integer, nullable=False)
    member_contributions: Mapped[list] = mapped_column(JSON, nullable=False)
    key_evidence_ids: Mapped[list] = mapped_column(JSON, nullable=False)
    key_conflicts: Mapped[list] = mapped_column(JSON, nullable=False)
    summary: Mapped[str] = mapped_column(String(2000), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CioRecommendation(Base):
    """The CIO's output for a run — PRD §12.5. One row per run: a run
    produces at most one recommendation, hence the unique run_id."""

    __tablename__ = "cio_recommendations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("pipeline_runs.id"), unique=True, nullable=False)
    symbol: Mapped[str] = mapped_column(String(10), nullable=False)
    decision: Mapped[str] = mapped_column(String(20), nullable=False)
    instrument: Mapped[str | None] = mapped_column(String(50), nullable=True)
    candidate: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    confidence: Mapped[int] = mapped_column(Integer, nullable=False)
    thesis: Mapped[str] = mapped_column(String(4000), nullable=False)
    director_contributions: Mapped[list] = mapped_column(JSON, nullable=False)
    supporting_evidence_ids: Mapped[list] = mapped_column(JSON, nullable=False)
    contradicting_evidence_ids: Mapped[list] = mapped_column(JSON, nullable=False)
    risk_summary: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    invalidation_conditions: Mapped[list] = mapped_column(JSON, nullable=False)
    exit_triggers: Mapped[list] = mapped_column(JSON, nullable=False)
    # Nullable in Phase 1 — see PipelineRun.market_snapshot_id.
    market_snapshot_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    # PRD D53: only a full five-stage committee produces an actionable
    # recommendation. Phase 1 only builds Analysis + a minimal CIO step, so
    # actionable is always False here — enforced in service logic, not a DB
    # constraint (the column just records what was decided).
    actionable: Mapped[bool] = mapped_column(Boolean, nullable=False)
    stage_coverage: Mapped[dict] = mapped_column(JSON, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
