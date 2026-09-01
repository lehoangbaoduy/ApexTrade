"""Shared portfolio DIS/VaR snapshot — PRD §17.4/§17.5. Spec: APEXTR-INFRA-047.

`port_risk`/`corr_shield_ag` specialists and risk_director.py's real
dis_before/var_before_pct_nav all need the same real open-position
exposures, aligned Alpaca-bar returns, and real cash-plus-market-value NAV;
this module computes that once so none of these three consumers report
from independently (and potentially inconsistently) computed snapshots.

NAV here is real mark-to-market: ledger cash + the same real spot-priced
equity exposure already computed for DIS/VaR below — not the M1 ledger's
own `net_liq` (cash + cost basis only, no live pricing yet as of M1), since
that would make a VaR percentage a real numerator over a stale-cost-basis
denominator. This module is the one place real spot prices are already
being fetched, so it is the correct place to compute mark-to-market NAV
too, rather than adding a second pricing path.

Scope note (also in dis.py): only EQUITY positions contribute exposure
here. Option-position delta-equivalent exposure integrates once M3/M4
introduce real option trade candidates to validate against — an
option-only book is treated as NO_POSITIONS for now, not fabricated as
zero-exposure equity data.
"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ledger.models import Position
from app.ledger.service import get_or_create_ledger
from app.market.providers.alpaca import get_bars
from app.risk.dis import CORRELATION_WINDOW_SESSIONS, compute_dis


async def get_portfolio_dis_snapshot(session: AsyncSession) -> dict | None:
    ledger = await get_or_create_ledger(session)
    positions = (
        await session.execute(select(Position).where(Position.status == "OPEN"))
    ).scalars().all()

    exposures: dict[str, float] = {}
    returns_by_symbol: dict[str, list[float]] = {}

    for position in positions:
        if position.instrument_type != "EQUITY" or position.quantity is None:
            continue

        bars_result = await get_bars(position.symbol, limit=CORRELATION_WINDOW_SESSIONS + 5)
        if not bars_result.ok or not bars_result.bars:
            # A real held position with no obtainable real price data is a
            # genuine data-source failure, not an honest "no positions".
            return None

        bars = sorted(bars_result.bars, key=lambda bar: bar["t"])
        closes = [bar["c"] for bar in bars]
        spot = closes[-1]
        exposures[position.symbol] = exposures.get(position.symbol, 0.0) + position.quantity * spot
        returns_by_symbol[position.symbol] = [
            (closes[i] - closes[i - 1]) / closes[i - 1] for i in range(1, len(closes)) if closes[i - 1]
        ]

    dis_result = compute_dis(exposures=exposures, returns_by_symbol=returns_by_symbol)
    nav = ledger.cash + sum(exposures.values())
    return {**dis_result, "exposures": exposures, "returns_by_symbol": returns_by_symbol, "nav": nav}
