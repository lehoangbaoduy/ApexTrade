from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.market.eligibility import evaluate_eligibility
from app.market.health import evaluate_probe
from app.market.models import ProviderHealth
from app.market.providers.alpaca import get_asset

MAX_LAST_ERROR_LENGTH = 1000  # matches ProviderHealth.last_error column width

# Stable, generic reason strings for provider-unavailable responses. The
# underlying adapter's degraded_reason can contain leaked implementation
# detail (e.g. an httpx exception class name) — security review flagged
# passing that raw string through to API callers as an info-disclosure risk.
ASSET_LOOKUP_UNAVAILABLE_REASON = "asset lookup provider unavailable"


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


@dataclass(frozen=True)
class SymbolLookupResult:
    symbol: str
    eligible: bool
    reason: str
    asset_class: str | None
    tradable: bool | None
    source: str  # "alpaca" | "unavailable"


async def resolve_and_check_symbol(symbol: str) -> SymbolLookupResult:
    """Shared orchestration for both /assets/{symbol} and /bars/{symbol}:
    resolve the symbol via the Alpaca adapter, then gate it through
    evaluate_eligibility (FR-1301) so both routes apply identical
    crypto/VIX/asset-class rejection instead of duplicating the logic."""
    lookup = await get_asset(symbol)
    if not lookup.ok:
        return SymbolLookupResult(
            symbol=symbol,
            eligible=False,
            reason=ASSET_LOOKUP_UNAVAILABLE_REASON,
            asset_class=None,
            tradable=None,
            source="unavailable",
        )

    eligibility = evaluate_eligibility(symbol, lookup.asset_class, lookup.tradable)
    return SymbolLookupResult(
        symbol=symbol,
        eligible=eligibility.eligible,
        reason=eligibility.reason,
        asset_class=lookup.asset_class,
        tradable=lookup.tradable,
        source="alpaca",
    )
