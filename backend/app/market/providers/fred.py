from dataclasses import dataclass

import httpx

from app.core.settings import get_settings
from app.market.providers._parsing import parse_json_object

REQUEST_TIMEOUT_SECONDS = 10.0


@dataclass(frozen=True)
class SeriesObservationsResult:
    ok: bool
    observations: list[dict] | None
    degraded_reason: str | None = None


async def get_series_observations(series_id: str) -> SeriesObservationsResult:
    settings = get_settings()
    if not settings.fred_api_key:
        return SeriesObservationsResult(False, None, "FRED API key not configured")

    url = f"{settings.fred_base_url}/series/observations"
    params = {"series_id": series_id, "api_key": settings.fred_api_key, "file_type": "json"}
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            response = await client.get(url, params=params)
    except httpx.HTTPError as exc:
        return SeriesObservationsResult(False, None, f"FRED observations request failed: {type(exc).__name__}")

    if response.status_code != 200:
        return SeriesObservationsResult(False, None, f"FRED observations request returned HTTP {response.status_code}")

    body, parse_error = parse_json_object(response)
    if parse_error:
        return SeriesObservationsResult(False, None, f"FRED observations: {parse_error}")
    return SeriesObservationsResult(True, body.get("observations", []))
