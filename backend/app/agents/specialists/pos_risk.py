"""Position Risk specialist context gathering — PRD §7.1 pos_risk. Spec:
APEXTR-INFRA-038.

Reuses the same real Alpaca daily bars app.agents.specialists.tech already
consumes, but reads them through a risk lens (realized volatility, intraday
range, liquidity) rather than tech's directional-signal lens (SMA crossover,
pct change). Only the fields actually computed here are ever claimed to the
LLM (NFR-0001) — no VaR/Greeks/portfolio exposure, since those need a real
position size this specialist doesn't have (see registry.py's RISK_MODES
docstring for why port_risk/opts_risk/corr_shield_ag stay PAUSED instead of
attempting the same thing without real data).

rating in this specialist's SpecialistOutput is reinterpreted as
risk-supportive vs. risk-elevated, not literal market direction: BULLISH =
volatility/liquidity look acceptable for taking a position, BEARISH =
elevated single-name risk (high realized vol, thin liquidity, wide range),
NEUTRAL = mixed/inconclusive. Documented here since the schema itself
doesn't carry this distinction — see prompts/pos_risk.py for the exact
framing given to the model.
"""
from statistics import pstdev
from typing import Any

from app.market.providers.alpaca import get_bars

# 20-session realized-volatility window + the current bar being evaluated.
MIN_BARS_REQUIRED = 21


async def gather_context(symbol: str) -> dict[str, Any] | None:
    bars_result = await get_bars(symbol, limit=25)
    if not bars_result.ok or bars_result.bars is None or len(bars_result.bars) < MIN_BARS_REQUIRED:
        return None

    # get_bars' return order isn't a documented guarantee — sort ourselves,
    # same defensive posture as tech.py/scheduler/monitor.py.
    bars = sorted(bars_result.bars, key=lambda bar: bar["t"])
    window = bars[-21:]
    closes = [bar["c"] for bar in window]
    volumes = [bar["v"] for bar in window]

    daily_returns = [
        (closes[i] - closes[i - 1]) / closes[i - 1]
        for i in range(1, len(closes)) if closes[i - 1]
    ]
    # realized_volatility_pct_20d claims to be a real 20-session figure — a
    # zero/falsy close mid-window silently dropping a return pair must not
    # produce a shorter-window stdev under the same "20d" label (would
    # mislead the model about the signal's real time horizon). Fail closed
    # to None instead of quietly shrinking the window. Flagged MEDIUM by
    # code review.
    realized_volatility_pct_20d = (
        round(pstdev(daily_returns) * 100, 3) if len(daily_returns) == len(closes) - 1 else None
    )

    current = bars[-1]
    baseline_volumes = volumes[:-1]
    mean_baseline_volume = sum(baseline_volumes) / len(baseline_volumes) if baseline_volumes else None
    relative_volume = current["v"] / mean_baseline_volume if mean_baseline_volume else None

    high, low, close = current.get("h"), current.get("l"), current.get("c")
    day_range_pct = round((high - low) / close * 100, 3) if high is not None and low is not None and close else None

    return {
        "position_risk_evidence_ids": ["alpaca:bars"],
        "position_risk_features": {
            "realized_volatility_pct_20d": realized_volatility_pct_20d,
            "day_range_pct": day_range_pct,
            "relative_volume": relative_volume,
        },
    }
