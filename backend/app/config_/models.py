import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

# Single shared organization — one row, looked up by this fixed id. There is
# exactly one desk (D9: 2-5 named users, one shared organization).
ORG_CONFIG_SINGLETON_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


class OrganizationConfig(Base):
    __tablename__ = "organization_config"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=lambda: ORG_CONFIG_SINGLETON_ID)
    risk_policy: Mapped[dict] = mapped_column(JSON)
    scheduler_policy: Mapped[dict] = mapped_column(JSON)
    budget_policy: Mapped[dict] = mapped_column(JSON)
    paper_trading_only: Mapped[bool] = mapped_column(Boolean, default=True)
    risk_approval_required: Mapped[bool] = mapped_column(Boolean, default=True)
    revision: Mapped[int] = mapped_column(Integer, default=1)


class ConfigRevision(Base):
    __tablename__ = "config_revisions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    revision: Mapped[int] = mapped_column(Integer)
    changed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class UserPreferences(Base):
    __tablename__ = "user_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), primary_key=True)
    focus_symbol: Mapped[str | None] = mapped_column(String(10), nullable=True)
    theme: Mapped[str] = mapped_column(String(20), default="dark")
