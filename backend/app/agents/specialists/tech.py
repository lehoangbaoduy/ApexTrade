"""Tech specialist context gathering — real indicators computed from Alpaca
daily bars. Spec: APEXTR-INFRA-016.

Only the indicators actually computed here are ever claimed to the LLM
(pct_change_1d/5d, sma_20, price_vs_sma_20, relative_volume) — no RSI/VWAP/
other indicator is fabricated. The PRD §12.1 example output is illustrative,
not a literal requirement to compute every named indicator.
"""
from typing import Any

from app.market.providers.alpaca import get_bars

# 20-bar SMA baseline + the current bar being evaluated against it.
MIN_BARS_REQUIRED = 21


async def gather_context(symbol: str) -> dict[str, Any] | None:
    bars_result = await get_bars(symbol, limit=25)
    if not bars_result.ok or bars_result.bars is None or len(bars_result.bars) < MIN_BARS_REQUIRED:
        return None

    # get_bars' return order isn't a documented guarantee — sort ourselves,
    # same defensive posture as scheduler/monitor.py (spec 014).
    bars = sorted(bars_result.bars, key=lambda bar: bar["t"])

    current = bars[-1]
    baseline = bars[-21:-1]
    baseline_closes = [bar["c"] for bar in baseline]
    baseline_volumes = [bar["v"] for bar in baseline]

    prior_close = bars[-2]["c"]
    five_day_ago_close = bars[-6]["c"]
    sma_20 = sum(baseline_closes) / len(baseline_closes)
    mean_baseline_volume = sum(baseline_volumes) / len(baseline_volumes)

    pct_change_1d = (current["c"] - prior_close) / prior_close * 100 if prior_close else None
    pct_change_5d = (current["c"] - five_day_ago_close) / five_day_ago_close * 100 if five_day_ago_close else None
    relative_volume = current["v"] / mean_baseline_volume if mean_baseline_volume else None

    if current["c"] > sma_20:
        price_vs_sma_20 = "above"
    elif current["c"] < sma_20:
        price_vs_sma_20 = "below"
    else:
        price_vs_sma_20 = "at"

    return {
        "technical_features": {
            "pct_change_1d": pct_change_1d,
            "pct_change_5d": pct_change_5d,
            "sma_20": sma_20,
            "price_vs_sma_20": price_vs_sma_20,
            "relative_volume": relative_volume,
        }
    }
