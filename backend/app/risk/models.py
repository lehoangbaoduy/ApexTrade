"""Risk data model — PRD §12.3/§17.7. Spec: APEXTR-INFRA-037.

RiskEnvelope is a dedicated table, not folded into the generic
DirectorSynthesis shape — its schema (status/limits/allowed classes/DIS/VaR)
is structurally distinct, mirroring CioRecommendation's own precedent of a
dedicated table for a Director whose output doesn't fit the generic
stance/confidence/agreement_pct shape.

dis_before/var_before_pct_nav are real as of Phase 4 M2 (APEXTR-INFRA-047):
the M1 ledger gives real open-position exposure, and app/risk/dis.py/
app/risk/var.py compute real scores from it via
app/risk/portfolio_snapshot.py. dis_min_after/var_max_after_pct_nav stay
nullable and null until Phase 4 M3 supplies real TradeCandidate legs to
project post-construction impact against — an expected phase-scoped gap
(no PAUSED-specialist-style risk_flags noise for it), not a data-quality
degradation.

CircuitBreakerEvent is an append-only log, not a single mutable state row —
mirrors this codebase's existing "derive current state from the most
recent row" idiom (health.py's get_agent_health already does this for
AgentRun/DirectorSynthesis). Current status is derived by
circuit_breaker.get_breaker_status(), not stored redundantly here.
"""
import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RiskEnvelope(Base):
    """The Risk Director's output for a run — PRD §12.3/§17.2. One row per
    run, written once RISK_APPROVAL completes (spec APEXTR-INFRA-039)."""

    __tablename__ = "risk_envelopes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # unique=True alone (no separate index=True) — Postgres's unique
    # constraint already creates a backing index, and CioRecommendation's
    # own run_id column uses this exact same precedent. Adding index=True
    # here would emit a second, separate index that the corresponding
    # Alembic migration can't cleanly mirror (SQLAlchemy's create_all folds
    # unique+index into one object; Alembic's explicit UniqueConstraint +
    # create_index emits two) — flagged HIGH by code review as a real
    # test-vs-production schema divergence.
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pipeline_runs.id"), unique=True, nullable=False
    )
    # index=True: risk/service.py's get_latest_envelope_for_symbol() filters
    # on this column on every GET /api/risk/snapshot and POST
    # /api/reports/risk call (APEXTR-INFRA-043) -- same class of defect as
    # APEXTR-API-001's agent_id/director_id indexes.
    symbol: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    max_position_pct_nav: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_loss_pct_nav: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_contracts: Mapped[int | None] = mapped_column(Integer, nullable=True)
    allowed_strategy_classes: Mapped[list] = mapped_column(JSON, nullable=False)
    prohibited_actions: Mapped[list] = mapped_column(JSON, nullable=False)
    required_exit_conditions: Mapped[list] = mapped_column(JSON, nullable=False)
    risk_flags: Mapped[list] = mapped_column(JSON, nullable=False)
    # Nullable pending Phase 4's real portfolio ledger — see module docstring.
    dis_before: Mapped[float | None] = mapped_column(Float, nullable=True)
    dis_min_after: Mapped[float | None] = mapped_column(Float, nullable=True)
    var_before_pct_nav: Mapped[float | None] = mapped_column(Float, nullable=True)
    var_max_after_pct_nav: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CircuitBreakerEvent(Base):
    """One row per trip/clear — PRD §17.7. Append-only; current status is
    derived from the most recent row by circuit_breaker.get_breaker_status(),
    never stored as a separate mutable column (see module docstring)."""

    __tablename__ = "circuit_breaker_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_type: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    # Nullable: a TRIGGERED event always has a run; a CLEARED event never does.
    triggered_by_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pipeline_runs.id"), nullable=True
    )
    # Nullable: a TRIGGERED event never has a clearing user; a CLEARED event
    # always should, but the column stays nullable at the DB level the same
    # way PipelineRun.user_id does for a not-yet-fully-wired auth path.
    cleared_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
