from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ProviderHealth(Base):
    """One row per external provider this app has ever probed. A provider
    with no row yet has simply never been probed — the router treats that
    the same as UNAVAILABLE rather than fabricating a healthy default."""

    __tablename__ = "provider_health"

    provider_name: Mapped[str] = mapped_column(String(50), primary_key=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="UNAVAILABLE")
    consecutive_successes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(1000), nullable=True)
