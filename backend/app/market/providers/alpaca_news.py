"""Alpaca News provider adapter — evidence source for the news specialist
(Phase 1 M5). Mirrors app/market/providers/alpaca.py's pattern exactly.
Spec: APEXTR-INFRA-015.
"""
from dataclasses import dataclass

import httpx

from app.core.settings import get_settings
from app.market.providers._parsing import parse_json_object

REQUEST_TIMEOUT_SECONDS = 10.0


@dataclass(frozen=True)
class NewsResult:
    ok: bool
    articles: list[dict] | None
    degraded_reason: str | None = None


def _auth_headers(settings) -> dict[str, str]:
    return {
        "APCA-API-KEY-ID": settings.alpaca_api_key_id,
        "APCA-API-SECRET-KEY": settings.alpaca_api_secret_key,
    }


async def get_news(symbol: str, limit: int = 10) -> NewsResult:
    settings = get_settings()
    if not settings.alpaca_api_key_id or not settings.alpaca_api_secret_key:
        return NewsResult(False, None, "Alpaca API credentials not configured")

    url = f"{settings.alpaca_market_data_base_url}/v1beta1/news"
    params = {"symbols": symbol, "limit": limit, "sort": "desc", "exclude_contentless": "true"}
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            response = await client.get(url, headers=_auth_headers(settings), params=params)
    except httpx.HTTPError as exc:
        return NewsResult(False, None, f"Alpaca news request failed: {type(exc).__name__}")

    if response.status_code != 200:
        return NewsResult(False, None, f"Alpaca news request returned HTTP {response.status_code}")

    body, parse_error = parse_json_object(response)
    if parse_error:
        return NewsResult(False, None, f"Alpaca news: {parse_error}")

    # The upstream sort=desc param isn't a documented ordering guarantee —
    # sort explicitly, same defensive posture as scheduler/monitor.py's
    # bar-sorting fix (spec 014). A malformed article missing the sort key
    # must degrade honestly rather than crash the caller.
    try:
        articles = sorted(body.get("news", []), key=lambda a: a["created_at"], reverse=True)
    except KeyError as exc:
        return NewsResult(False, None, f"Alpaca news: article missing required field {exc}")
    return NewsResult(True, articles)
