import csv
import io
from dataclasses import dataclass

import httpx

from app.core.settings import get_settings

REQUEST_TIMEOUT_SECONDS = 10.0

# The documented EARNINGS_CALENDAR CSV columns we rely on to positively
# confirm we actually received earnings-calendar data, not a garbled/
# plain-text throttle notice that happens not to start with "{".
EXPECTED_CSV_COLUMNS = {"symbol", "reportDate"}


@dataclass(frozen=True)
class EarningsCalendarResult:
    ok: bool
    entries: list[dict] | None
    degraded_reason: str | None = None


async def get_earnings_calendar(symbol: str | None = None, horizon: str = "3month") -> EarningsCalendarResult:
    """Alpha Vantage's EARNINGS_CALENDAR endpoint returns CSV, unlike the
    JSON the other three adapters use — and can return HTTP 200 with a JSON
    {"Note"/"Information": ...} body instead of CSV when rate-limited, which
    must not be parsed as if it were real earnings data."""
    settings = get_settings()
    if not settings.alpha_vantage_api_key:
        return EarningsCalendarResult(False, None, "Alpha Vantage API key not configured")

    url = f"{settings.alpha_vantage_base_url}/query"
    params = {"function": "EARNINGS_CALENDAR", "horizon": horizon, "apikey": settings.alpha_vantage_api_key}
    if symbol:
        params["symbol"] = symbol

    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            response = await client.get(url, params=params)
    except httpx.HTTPError as exc:
        return EarningsCalendarResult(
            False, None, f"Alpha Vantage earnings calendar request failed: {type(exc).__name__}"
        )

    if response.status_code != 200:
        return EarningsCalendarResult(
            False, None, f"Alpha Vantage earnings calendar request returned HTTP {response.status_code}"
        )

    body_text = response.text
    if body_text.lstrip().startswith("{"):
        return EarningsCalendarResult(
            False, None, "Alpha Vantage rate-limited or returned an error payload instead of CSV"
        )

    reader = csv.DictReader(io.StringIO(body_text))
    if not EXPECTED_CSV_COLUMNS.issubset(set(reader.fieldnames or [])):
        # Positive validation, not just "doesn't look like JSON" — a plain-
        # text throttle notice or garbled body would otherwise parse as a
        # bogus single-column CSV with zero data rows, indistinguishable
        # from the legitimate "no earnings in this horizon" case (NFR-0001).
        return EarningsCalendarResult(False, None, "Alpha Vantage returned unexpected CSV format")

    entries = list(reader)
    return EarningsCalendarResult(True, entries)
