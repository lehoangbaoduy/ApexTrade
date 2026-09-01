"""Macro specialist context gathering — real FRED series + Alpha Vantage
earnings calendar. Spec: APEXTR-INFRA-016.

Prompt scope is deliberately limited to what these two sources actually
cover (Fed/CPI/GDP/unemployment, earnings timing) — no sector-rotation
claim, since no data source for that exists in this codebase.
"""
from typing import Any

from app.market.providers.alpha_vantage import get_earnings_calendar
from app.market.providers.fred import get_series_observations

# Real, well-known FRED series IDs covering what the macro specialist's
# prompt is scoped to: CPI, federal funds rate, GDP, unemployment.
FRED_SERIES_IDS = ("CPIAUCSL", "FEDFUNDS", "GDP", "UNRATE")


async def gather_context(symbol: str) -> dict[str, Any] | None:
    macro_series: dict[str, dict] = {}
    macro_evidence_ids: list[str] = []

    for series_id in FRED_SERIES_IDS:
        result = await get_series_observations(series_id)
        if result.ok and result.observations:
            macro_series[series_id] = result.observations[-1]
            macro_evidence_ids.append(f"fred:{series_id}")

    earnings_result = await get_earnings_calendar(symbol=symbol)
    earnings_calendar_entry = None
    if earnings_result.ok and earnings_result.entries:
        earnings_calendar_entry = earnings_result.entries[0]
        macro_evidence_ids.append("alpha_vantage:earnings_calendar")

    if not macro_series and earnings_calendar_entry is None:
        return None

    return {
        "macro_evidence_ids": macro_evidence_ids,
        "macro_series": macro_series,
        "earnings_calendar_entry": earnings_calendar_entry,
    }
