"""Real historical 1-day 95% VaR — PRD §17.5. Spec: APEXTR-INFRA-047.

PRD §17.5 specifies: align returns by trading date, use only common
observations, include equity and delta-equivalent option exposure, use
signed exposures for the P&L distribution. It does not specify a
percentile-interpolation method — this module uses linear interpolation
(the same convention numpy's default `percentile` method uses), documented
here rather than left implicit.

Historical P&L on each aligned day = sum_i signed_exposure_i * return_i —
a short position (negative exposure) on a day with a negative return
contributes *positive* P&L, exactly like a real short position. VaR_95 is
the magnitude of the 5th-percentile day's P&L, expressed as a percentage
of NAV, clamped to >= 0 (a profitable 5th-percentile day means no loss at
that confidence level, not a negative "VaR").

Reuses dis.py's MIN_COMMON_OBSERVATIONS/CORRELATION_WINDOW_SESSIONS
thresholds — PRD ties both DIS and VaR to the same "60 aligned sessions,
minimum 40 common observations" data-sufficiency bar, so there's exactly
one place data-sufficiency is defined, not two independent constants that
could drift apart.
"""
from app.risk.dis import MIN_COMMON_OBSERVATIONS


def _percentile(sorted_values: list[float], pct: float) -> float:
    n = len(sorted_values)
    if n == 1:
        return sorted_values[0]
    rank = pct * (n - 1)
    lower = int(rank)
    upper = min(lower + 1, n - 1)
    frac = rank - lower
    return sorted_values[lower] + frac * (sorted_values[upper] - sorted_values[lower])


def compute_var_95(*, exposures: dict[str, float], returns_by_symbol: dict[str, list[float]], nav: float) -> dict:
    """exposures: signed exposure per underlying symbol. returns_by_symbol:
    daily returns per symbol (chronological order), already restricted by
    the caller to the shared aligned window.

    Returns {"status": "OK"|"INCOMPLETE"|"NO_POSITIONS",
    "var_pct_nav": float|None, "reason": str|None}."""
    if not exposures:
        return {"status": "NO_POSITIONS", "var_pct_nav": 0.0, "reason": None}

    common_length = min((len(returns) for returns in returns_by_symbol.values()), default=0)
    if common_length < MIN_COMMON_OBSERVATIONS:
        return {
            "status": "INCOMPLETE",
            "var_pct_nav": None,
            "reason": f"Insufficient common observations (need >= {MIN_COMMON_OBSERVATIONS}, have {common_length})",
        }

    pnl_series = []
    for day in range(common_length):
        day_pnl = sum(
            exposures.get(symbol, 0.0) * returns_by_symbol[symbol][-common_length:][day]
            for symbol in returns_by_symbol
        )
        pnl_series.append(day_pnl)

    fifth_percentile_pnl = _percentile(sorted(pnl_series), 0.05)
    var_pct_nav = max(0.0, -fifth_percentile_pnl / nav * 100)
    return {"status": "OK", "var_pct_nav": var_pct_nav, "reason": None}
