from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import httpx

from app.core.settings import get_settings
from app.market.providers._parsing import parse_json_array, parse_json_object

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


@dataclass(frozen=True)
class OptionContractsResult:
    ok: bool
    contracts: list[dict] | None
    degraded_reason: str | None = None


@dataclass(frozen=True)
class OptionSnapshotsResult:
    ok: bool
    snapshots: dict | None
    degraded_reason: str | None = None


@dataclass(frozen=True)
class MarketClockResult:
    ok: bool
    is_open: bool | None
    next_open: str | None = None
    next_close: str | None = None
    degraded_reason: str | None = None


@dataclass(frozen=True)
class MarketCalendarResult:
    ok: bool
    days: list[dict] | None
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
    # Alpaca's bars endpoint returns only the current day's single bar when
    # `start` is omitted, regardless of `limit` -- confirmed live. `limit * 2`
    # calendar days covers `limit` trading days even across weekends/holidays.
    start = (datetime.now(UTC) - timedelta(days=limit * 2)).strftime("%Y-%m-%d")
    params = {"timeframe": timeframe, "limit": limit, "start": start}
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


async def get_option_contracts(underlying_symbol: str, expiration: str | None = None) -> OptionContractsResult:
    """Real listed option contracts (strike/expiration/type/OI) — PRD §13.6
    Alpaca primary. Confirmed live: trading API, not market data."""
    settings = get_settings()
    if not settings.alpaca_api_key_id or not settings.alpaca_api_secret_key:
        return OptionContractsResult(False, None, "Alpaca API credentials not configured")

    url = f"{settings.alpaca_trading_base_url}/v2/options/contracts"
    params = {"underlying_symbols": underlying_symbol}
    if expiration:
        params["expiration_date"] = expiration
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            response = await client.get(url, headers=_auth_headers(settings), params=params)
    except httpx.HTTPError as exc:
        return OptionContractsResult(False, None, f"Alpaca option contracts request failed: {type(exc).__name__}")

    if response.status_code != 200:
        return OptionContractsResult(False, None, f"Alpaca option contracts request returned HTTP {response.status_code}")

    body, parse_error = parse_json_object(response)
    if parse_error:
        return OptionContractsResult(False, None, f"Alpaca option contracts: {parse_error}")
    return OptionContractsResult(True, body.get("option_contracts", []))


async def get_option_snapshots(underlying_symbol: str) -> OptionSnapshotsResult:
    """Real indicative bid/ask quotes for an underlying's option chain —
    PRD §13.6. No Greeks/IV in this response (confirmed live) — those are
    always computed by backend/app/pricing/options.py, not read from here."""
    settings = get_settings()
    if not settings.alpaca_api_key_id or not settings.alpaca_api_secret_key:
        return OptionSnapshotsResult(False, None, "Alpaca API credentials not configured")

    url = f"{settings.alpaca_market_data_base_url}/v1beta1/options/snapshots/{underlying_symbol}"
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            response = await client.get(url, headers=_auth_headers(settings))
    except httpx.HTTPError as exc:
        return OptionSnapshotsResult(False, None, f"Alpaca option snapshots request failed: {type(exc).__name__}")

    if response.status_code != 200:
        return OptionSnapshotsResult(False, None, f"Alpaca option snapshots request returned HTTP {response.status_code}")

    body, parse_error = parse_json_object(response)
    if parse_error:
        return OptionSnapshotsResult(False, None, f"Alpaca option snapshots: {parse_error}")
    return OptionSnapshotsResult(True, body.get("snapshots", {}))


async def get_market_clock() -> MarketClockResult:
    """Real NYSE open/close state — PRD §16.7 market-hours gating."""
    settings = get_settings()
    if not settings.alpaca_api_key_id or not settings.alpaca_api_secret_key:
        return MarketClockResult(False, None, degraded_reason="Alpaca API credentials not configured")

    url = f"{settings.alpaca_trading_base_url}/v2/clock"
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            response = await client.get(url, headers=_auth_headers(settings))
    except httpx.HTTPError as exc:
        return MarketClockResult(False, None, degraded_reason=f"Alpaca clock request failed: {type(exc).__name__}")

    if response.status_code != 200:
        return MarketClockResult(False, None, degraded_reason=f"Alpaca clock request returned HTTP {response.status_code}")

    body, parse_error = parse_json_object(response)
    if parse_error:
        return MarketClockResult(False, None, degraded_reason=f"Alpaca clock: {parse_error}")
    return MarketClockResult(True, body.get("is_open"), body.get("next_open"), body.get("next_close"))


async def get_market_calendar(start: str, end: str) -> MarketCalendarResult:
    """Real NYSE holiday/early-close calendar — PRD §16.7 (DST/holiday/
    early-close aware, real exchange calendar, not hand-rolled)."""
    settings = get_settings()
    if not settings.alpaca_api_key_id or not settings.alpaca_api_secret_key:
        return MarketCalendarResult(False, None, "Alpaca API credentials not configured")

    url = f"{settings.alpaca_trading_base_url}/v2/calendar"
    params = {"start": start, "end": end}
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            response = await client.get(url, headers=_auth_headers(settings), params=params)
    except httpx.HTTPError as exc:
        return MarketCalendarResult(False, None, f"Alpaca calendar request failed: {type(exc).__name__}")

    if response.status_code != 200:
        return MarketCalendarResult(False, None, f"Alpaca calendar request returned HTTP {response.status_code}")

    body, parse_error = parse_json_array(response)
    if parse_error:
        return MarketCalendarResult(False, None, f"Alpaca calendar: {parse_error}")
    return MarketCalendarResult(True, body)
