"""Tradier sandbox options provider adapter — evidence source for the flow
specialist (kept PAUSED, see app/agents/specialists/registry.py).
Spec: APEXTR-INFRA-017.
"""
from dataclasses import dataclass

import httpx

from app.core.settings import get_settings
from app.market.providers._parsing import parse_json_object

REQUEST_TIMEOUT_SECONDS = 10.0


@dataclass(frozen=True)
class OptionsChainResult:
    ok: bool
    contracts: list[dict] | None
    degraded_reason: str | None = None


def _auth_headers(settings) -> dict[str, str]:
    return {"Authorization": f"Bearer {settings.tradier_api_key}", "Accept": "application/json"}


def _as_list(value):
    """Tradier's XML->JSON translation collapses a single-item collection to
    a bare object, and an empty one to null, instead of a one-item list —
    documented API behavior, not a data error."""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


async def _get_nearest_expiration(
    client: httpx.AsyncClient, headers: dict, base_url: str, symbol: str
) -> tuple[str | None, str | None]:
    try:
        response = await client.get(f"{base_url}/markets/options/expirations", headers=headers,
                                     params={"symbol": symbol})
    except httpx.HTTPError as exc:
        return None, f"Tradier expirations request failed: {type(exc).__name__}"

    if response.status_code != 200:
        return None, f"Tradier expirations request returned HTTP {response.status_code}"

    body, parse_error = parse_json_object(response)
    if parse_error:
        return None, f"Tradier expirations: {parse_error}"

    dates = _as_list((body.get("expirations") or {}).get("date"))
    if not dates:
        return None, "Tradier expirations: no expiration dates available"
    return sorted(dates)[0], None


async def get_options_chain(symbol: str) -> OptionsChainResult:
    settings = get_settings()
    if not settings.tradier_api_key:
        return OptionsChainResult(False, None, "Tradier API credentials not configured")

    headers = _auth_headers(settings)
    base_url = settings.tradier_base_url

    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
        expiration, error = await _get_nearest_expiration(client, headers, base_url, symbol)
        if error:
            return OptionsChainResult(False, None, error)

        try:
            response = await client.get(
                f"{base_url}/markets/options/chains", headers=headers,
                params={"symbol": symbol, "expiration": expiration, "greeks": "true"},
            )
        except httpx.HTTPError as exc:
            return OptionsChainResult(False, None, f"Tradier options chain request failed: {type(exc).__name__}")

        if response.status_code != 200:
            return OptionsChainResult(False, None, f"Tradier options chain request returned HTTP {response.status_code}")

        body, parse_error = parse_json_object(response)
        if parse_error:
            return OptionsChainResult(False, None, f"Tradier options chain: {parse_error}")

    contracts = _as_list((body.get("options") or {}).get("option"))
    return OptionsChainResult(True, contracts)
