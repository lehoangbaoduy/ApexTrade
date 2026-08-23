from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.db.base import get_session
from app.market.models import ProviderHealth
from app.market.schemas import ProviderHealthListResponse, ProviderHealthResponse
from app.market.service import get_all_provider_health

router = APIRouter()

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
