from dataclasses import dataclass

import httpx

from app.core.settings import get_settings
from app.market.providers._parsing import parse_json_object

REQUEST_TIMEOUT_SECONDS = 10.0


@dataclass(frozen=True)
class AssetLookupResult:
    ok: bool
    asset_class: str | None
    tradable: bool | None
    degraded_reason: str | None = None


@dataclass(frozen=True)
class BarsResult:
    ok: bool
    bars: list[dict] | None
    degraded_reason: str | None = None


def _auth_headers(settings) -> dict[str, str]:
    return {
        "APCA-API-KEY-ID": settings.alpaca_api_key_id,
        "APCA-API-SECRET-KEY": settings.alpaca_api_secret_key,
    }


async def get_asset(symbol: str) -> AssetLookupResult:
    """Asset class/tradability lookup — lives on Alpaca's *trading* API, a
    different base URL from market data (paper-trading base per locked
    project decision)."""
    settings = get_settings()
    if not settings.alpaca_api_key_id or not settings.alpaca_api_secret_key:
        return AssetLookupResult(False, None, None, "Alpaca API credentials not configured")

    url = f"{settings.alpaca_trading_base_url}/v2/assets/{symbol}"
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            response = await client.get(url, headers=_auth_headers(settings))
    except httpx.HTTPError as exc:
        return AssetLookupResult(False, None, None, f"Alpaca asset lookup request failed: {type(exc).__name__}")

    if response.status_code != 200:
        return AssetLookupResult(False, None, None, f"Alpaca asset lookup returned HTTP {response.status_code}")

    body, parse_error = parse_json_object(response)
    if parse_error:
        return AssetLookupResult(False, None, None, f"Alpaca asset lookup: {parse_error}")
    return AssetLookupResult(True, body.get("class"), body.get("tradable"))


async def get_bars(symbol: str, timeframe: str = "1Day", limit: int = 100) -> BarsResult:
    settings = get_settings()
    if not settings.alpaca_api_key_id or not settings.alpaca_api_secret_key:
        return BarsResult(False, None, "Alpaca API credentials not configured")

    url = f"{settings.alpaca_market_data_base_url}/v2/stocks/{symbol}/bars"
    params = {"timeframe": timeframe, "limit": limit}
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            response = await client.get(url, headers=_auth_headers(settings), params=params)
    except httpx.HTTPError as exc:
        return BarsResult(False, None, f"Alpaca bars request failed: {type(exc).__name__}")

    if response.status_code != 200:
        return BarsResult(False, None, f"Alpaca bars request returned HTTP {response.status_code}")

    body, parse_error = parse_json_object(response)
    if parse_error:
        return BarsResult(False, None, f"Alpaca bars: {parse_error}")
    return BarsResult(True, body.get("bars", []))
