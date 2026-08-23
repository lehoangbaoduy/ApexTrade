from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.market.health import evaluate_probe
from app.market.models import ProviderHealth

MAX_LAST_ERROR_LENGTH = 1000  # matches ProviderHealth.last_error column width


async def record_probe_result(
    session: AsyncSession, provider_name: str, success: bool, error: str | None = None
) -> ProviderHealth:
    row = await session.get(ProviderHealth, provider_name)
    if row is None:
        row = ProviderHealth(provider_name=provider_name, status="UNAVAILABLE", consecutive_successes=0)
        session.add(row)
        try:
            await session.flush()
        except IntegrityError:
            # Concurrent first-probe race for the same provider — the other
            # request's row is the real one now, re-fetch rather than erroring.
            await session.rollback()
            row = await session.get(ProviderHealth, provider_name)

    new_status, new_count = evaluate_probe(row.status, row.consecutive_successes, success)
    row.status = new_status
    row.consecutive_successes = new_count
    row.last_checked_at = datetime.now(UTC)
    row.last_error = None if success else (error[:MAX_LAST_ERROR_LENGTH] if error else None)

    await session.commit()
    await session.refresh(row)
    return row


async def get_all_provider_health(session: AsyncSession) -> list[ProviderHealth]:
    return list((await session.execute(select(ProviderHealth))).scalars().all())
