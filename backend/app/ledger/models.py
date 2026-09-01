"""Shared paper ledger data model — PRD §16.1/§16.2/§16.5. Spec: APEXTR-INFRA-046.

LEDGER_ACCOUNT_SINGLETON_ID mirrors ORG_CONFIG_SINGLETON_ID's precedent
(config_/models.py): there is exactly one shared paper-trading fund (D9),
so it is looked up by a fixed id rather than queried/filtered.

Position covers both equities and multi-leg options. Equities use
`quantity`/`avg_cost` directly; options carry their legs in the child
PositionLeg table (PRD §16.5's 15-strategy catalog needs per-leg
strike/expiration/right/contracts/avg_cost, not a single scalar). Every
Position and Order row carries the outcome-linkage columns
(realized_pnl/closed_at/originating_run_id/originating_recommendation_id)
Phase 6's Post-Trade Auditor will need — Phase 4 does not build that
Auditor UI itself (PRD's Phase 6 deliverable), only persists the linkage
so Phase 6 has real history to analyze instead of arriving with an
auditor and no auditable history.

Order/OrderLeg mirror Position/PositionLeg's shape for order-time intent.
`client_order_id`'s uniqueness constraint is what makes
`ledger/service.py`'s `open_position` idempotent — a retried commit with
the same id never double-books.
"""
import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

LEDGER_ACCOUNT_SINGLETON_ID = uuid.UUID("00000000-0000-0000-0000-000000000002")


class LedgerAccount(Base):
    """The one shared paper-trading fund — PRD §16.1: starts at exactly
    $100,000.00, USD only, authoritative Postgres ledger."""

    __tablename__ = "ledger_accounts"
    __table_args__ = (CheckConstraint("cash >= 0", name="ck_ledger_accounts_cash_nonnegative"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=lambda: LEDGER_ACCOUNT_SINGLETON_ID)
    cash: Mapped[float] = mapped_column(Float, nullable=False)
    starting_nav: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Position(Base):
    """One held instrument — an equity holding or an options strategy
    (legs in PositionLeg). Outcome-linkage columns feed Phase 6's
    Post-Trade Auditor once it exists (see module docstring)."""

    __tablename__ = "positions"
    __table_args__ = (CheckConstraint("status IN ('OPEN', 'CLOSED')", name="ck_positions_status_known_values"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    instrument_type: Mapped[str] = mapped_column(String(10), nullable=False)  # "EQUITY" | "OPTION"
    symbol: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(10), nullable=False)  # "OPEN" | "CLOSED"
    # Equity-only fields; null for OPTION positions (legs carry the shape instead).
    quantity: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_cost: Mapped[float | None] = mapped_column(Float, nullable=True)
    realized_pnl: Mapped[float | None] = mapped_column(Float, nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    originating_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pipeline_runs.id"), nullable=True
    )
    originating_recommendation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cio_recommendations.id"), nullable=True
    )
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PositionLeg(Base):
    """One leg of an options Position — strike/expiration/right/contracts/
    avg_cost, per PRD §16.5's multi-leg strategy catalog. `contracts` is
    signed: positive = long, negative = short."""

    __tablename__ = "position_legs"
    __table_args__ = (CheckConstraint("contracts != 0", name="ck_position_legs_contracts_nonzero"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    position_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("positions.id"), nullable=False, index=True
    )
    strike: Mapped[float] = mapped_column(Float, nullable=False)
    expiration: Mapped[date] = mapped_column(Date, nullable=False)
    right: Mapped[str] = mapped_column(String(4), nullable=False)  # "CALL" | "PUT"
    contracts: Mapped[int] = mapped_column(Integer, nullable=False)
    avg_cost: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Order(Base):
    """Order-time intent, mirroring Position's shape. `client_order_id`'s
    uniqueness constraint is what makes commit idempotent — see module
    docstring."""

    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("client_order_id", name="uq_orders_client_order_id"),
        CheckConstraint("status IN ('PENDING', 'FILLED', 'REJECTED')", name="ck_orders_status_known_values"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    client_order_id: Mapped[str] = mapped_column(String(100), nullable=False)
    instrument_type: Mapped[str] = mapped_column(String(10), nullable=False)
    symbol: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(10), nullable=False)  # "PENDING" | "FILLED" | "REJECTED"
    rejection_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    position_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("positions.id"), nullable=True)
    originating_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("pipeline_runs.id"), nullable=True
    )
    originating_recommendation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cio_recommendations.id"), nullable=True
    )
    filled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OrderLeg(Base):
    """One leg of a multi-leg option Order — mirrors PositionLeg's shape."""

    __tablename__ = "order_legs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("orders.id"), nullable=False, index=True)
    strike: Mapped[float] = mapped_column(Float, nullable=False)
    expiration: Mapped[date] = mapped_column(Date, nullable=False)
    right: Mapped[str] = mapped_column(String(4), nullable=False)
    contracts: Mapped[int] = mapped_column(Integer, nullable=False)
    avg_cost: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
