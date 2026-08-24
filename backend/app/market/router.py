from fastapi import APIRouter, Depends, Path
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.db.base import get_session
from app.market.models import ProviderHealth
from app.market.providers.alpaca import get_bars
from app.market.schemas import (
    AssetLookupResponse,
    BarsLookupResponse,
    ProviderHealthListResponse,
    ProviderHealthResponse,
)
from app.market.service import get_all_provider_health, resolve_and_check_symbol

router = APIRouter()

# Equity ticker shape only (letters, optional single-letter/two-letter share
# class suffix like BRK.A) — validated at this boundary before the symbol is
# ever interpolated into an outbound Alpaca URL (security review: an
# unvalidated symbol could otherwise be crafted to traverse to a different
# upstream Alpaca endpoint, e.g. "AAPL/../../v2/orders").
SYMBOL_PATH_PATTERN = r"^[A-Za-z]{1,6}(\.[A-Za-z]{1,2})?$"

# Generic reason for a bars fetch failure — mirrors resolve_and_check_symbol's
# own generic-reason treatment so the specific upstream error (which can
# contain leaked implementation detail like an httpx exception class name)
# never reaches the API response body.
BARS_LOOKUP_UNAVAILABLE_REASON = "bars provider unavailable"

# Providers with a real adapter as of Phase 0 (§31) — each gets its actual
# recorded status, defaulting to UNAVAILABLE (never a fabricated HEALTHY)
# until it has actually been probed.
IMPLEMENTED_PROVIDERS = ["alpaca_market_data", "alpaca_trading", "fred", "sec_edgar", "alpha_vantage"]

# Providers whose adapters don't exist yet — News/options land with the
# Analyst specialists (Phase 1+), options chain in Phase 4. An honest
# "not implemented" state satisfies NFR-0001; a fabricated health check
# would not.
NOT_YET_IMPLEMENTED_PROVIDERS = ["news", "options_chain", "anthropic_directors"]


def _response_for_row(provider_name: str, row: ProviderHealth | None) -> ProviderHealthResponse:
    if row is None:
        return ProviderHealthResponse(
            provider_name=provider_name,
            status="UNAVAILABLE",
            consecutive_successes=0,
            last_checked_at=None,
            last_error="not yet probed",
        )
    return ProviderHealthResponse(
        provider_name=row.provider_name,
        status=row.status,
        consecutive_successes=row.consecutive_successes,
        last_checked_at=row.last_checked_at,
        last_error=row.last_error,
    )


@router.get("/api/providers/health", response_model=ProviderHealthListResponse)
async def get_provider_health(
    user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session)
) -> ProviderHealthListResponse:
    rows_by_name = {row.provider_name: row for row in await get_all_provider_health(session)}
    providers = [_response_for_row(name, rows_by_name.get(name)) for name in IMPLEMENTED_PROVIDERS]

    for provider_name in NOT_YET_IMPLEMENTED_PROVIDERS:
        providers.append(
            ProviderHealthResponse(
                provider_name=provider_name,
                status="NOT_IMPLEMENTED",
                consecutive_successes=0,
                last_checked_at=None,
                last_error=None,
            )
        )

    return ProviderHealthListResponse(providers=providers)


@router.get("/api/market/assets/{symbol}", response_model=AssetLookupResponse)
async def get_asset_lookup(
    symbol: str = Path(..., pattern=SYMBOL_PATH_PATTERN),
    user: User = Depends(get_current_user),
) -> AssetLookupResponse:
    result = await resolve_and_check_symbol(symbol)
    return AssetLookupResponse(
        symbol=result.symbol,
        eligible=result.eligible,
        reason=result.reason,
        asset_class=result.asset_class,
        tradable=result.tradable,
        source=result.source,
    )


@router.get("/api/market/bars/{symbol}", response_model=BarsLookupResponse)
async def get_symbol_bars(
    symbol: str = Path(..., pattern=SYMBOL_PATH_PATTERN),
    user: User = Depends(get_current_user),
) -> BarsLookupResponse:
    lookup = await resolve_and_check_symbol(symbol)
    if not lookup.eligible:
        return BarsLookupResponse(symbol=symbol, eligible=False, reason=lookup.reason, source=lookup.source, bars=None)

    bars_result = await get_bars(symbol)
    if not bars_result.ok:
        return BarsLookupResponse(
            symbol=symbol, eligible=False, reason=BARS_LOOKUP_UNAVAILABLE_REASON, source="unavailable", bars=None
        )

    return BarsLookupResponse(symbol=symbol, eligible=True, reason="eligible", source="alpaca", bars=bars_result.bars)
