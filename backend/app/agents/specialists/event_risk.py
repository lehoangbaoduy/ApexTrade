"""Event Risk specialist context gathering — PRD §7.1 event_risk. Spec:
APEXTR-INFRA-038.

Reuses the same real Alpha Vantage earnings calendar
app.agents.specialists.macro already consumes, but for a distinct purpose:
macro reads it to note the earnings entry's existence as one input among
several macro series; event_risk reads it specifically for catalyst-
proximity — how many real calendar days until the next known earnings
print, a genuine binary-event risk signal independent of macro's own
CPI/FOMC-print framing. Returns None (fails closed, no LLM call) if the
calendar call fails, has no entries, or the reportDate field is missing/
unparseable — never fabricates a proximity number from absent data
(NFR-0001).

rating in this specialist's SpecialistOutput is reinterpreted the same way
pos_risk.py's is: BULLISH = no near-term catalyst (risk-supportive),
BEARISH = an imminent earnings print (risk-elevated), NEUTRAL = borderline.
See prompts/event_risk.py for the exact framing given to the model.
"""
from datetime import UTC, datetime
from typing import Any

from app.market.providers.alpha_vantage import get_earnings_calendar


async def gather_context(symbol: str) -> dict[str, Any] | None:
    result = await get_earnings_calendar(symbol=symbol)
    if not result.ok or not result.entries:
        return None

    entry = result.entries[0]
    report_date_str = entry.get("reportDate")
    if not report_date_str:
        return None
    try:
        report_date = datetime.strptime(report_date_str, "%Y-%m-%d").date()
    except ValueError:
        return None

    # A reportDate already in the past isn't a forward-looking catalyst —
    # treating it as one would report a fabricated "imminent" proximity for
    # an event that already happened (NFR-0001). Flagged HIGH by code
    # review. UTC is used for "today" here, same as every other module in
    # this codebase (tech.py/macro.py/service.py) — days_until_earnings is
    # a day-granularity estimate, not a precise ET market-hours boundary.
    today = datetime.now(UTC).date()
    if report_date < today:
        return None

    days_until_earnings = (report_date - today).days

    return {
        "event_evidence_ids": ["alpha_vantage:earnings_calendar"],
        "days_until_earnings": days_until_earnings,
        "next_earnings_date": report_date_str,
    }
