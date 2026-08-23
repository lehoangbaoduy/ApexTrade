from dataclasses import dataclass

import httpx

from app.core.settings import get_settings
from app.market.providers._parsing import parse_json_object

REQUEST_TIMEOUT_SECONDS = 10.0


@dataclass(frozen=True)
class CompanyFactsResult:
    ok: bool
    facts: dict | None
    degraded_reason: str | None = None


async def get_company_facts(cik: str) -> CompanyFactsResult:
    """SEC EDGAR company-facts lookup scaffold. The fair-access policy
    requires a real contact User-Agent on every request (403 otherwise) — we
    never fabricate one, so an unset `sec_edgar_user_agent` is Unavailable,
    not a crash and not a request sent with a made-up identity."""
    settings = get_settings()
    if not settings.sec_edgar_user_agent:
        return CompanyFactsResult(False, None, "SEC EDGAR contact User-Agent not configured")

    padded_cik = cik.zfill(10)
    url = f"{settings.sec_edgar_base_url}/api/xbrl/companyfacts/CIK{padded_cik}.json"
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            response = await client.get(url, headers={"User-Agent": settings.sec_edgar_user_agent})
    except httpx.HTTPError as exc:
        return CompanyFactsResult(False, None, f"SEC EDGAR company facts request failed: {type(exc).__name__}")

    if response.status_code != 200:
        return CompanyFactsResult(False, None, f"SEC EDGAR company facts request returned HTTP {response.status_code}")

    body, parse_error = parse_json_object(response)
    if parse_error:
        return CompanyFactsResult(False, None, f"SEC EDGAR company facts: {parse_error}")
    return CompanyFactsResult(True, body)
