"""Real DIS (Diversification/Exposure Score) — PRD §17.4. Spec: APEXTR-INFRA-047.

PRD §17.4 specifies the inputs precisely (exposure = qty*spot for equity /
contracts*100*delta*spot for options; aggregate by underlying; absolute
value; normalize weights to sum to 1; 60-session correlation window,
minimum 40 common observations, else "incomplete" — auto-execution blocked
rather than assuming zero correlation) but does not give a literal
closed-form scalar DIS formula. This module's formula is this project's own
documented design decision (see IMPLEMENTATION_PLAN.md's Phase 4 M2 entry):

    w_i = |exposure_i| / sum(|exposure_i|)                     (PRD's own normalization)
    HHI_corr = sum_i sum_j w_i * w_j * corr_ij   (corr_ii = 1 always)
    DIS = 100 * (1 - HHI_corr), clamped to [0, 100]

A single fully-concentrated position -> HHI_corr = 1 -> DIS = 0. Many
low-correlation, evenly-weighted positions -> HHI_corr small -> DIS near
100. Perfect correlation between names defeats nominal diversification
even with many names (HHI_corr -> 1 regardless of weight spread), which is
the entire point of using a correlation-adjusted concentration index
instead of a plain Herfindahl-on-weights score.

Scope note: exposure is computed for equity positions from the real M1
ledger (qty * spot); option-position delta-equivalent exposure integrates
once M3/M4 introduce real option trade candidates to validate against —
until then the ledger holds no option positions for this to compute
against anyway, so there is nothing to fabricate in the meantime.
"""
import statistics

MIN_COMMON_OBSERVATIONS = 40
CORRELATION_WINDOW_SESSIONS = 60


def compute_correlation(returns_a: list[float], returns_b: list[float]) -> float | None:
    n = min(len(returns_a), len(returns_b))
    if n < MIN_COMMON_OBSERVATIONS:
        return None
    a, b = returns_a[-n:], returns_b[-n:]
    if statistics.pstdev(a) == 0 or statistics.pstdev(b) == 0:
        return 0.0
    return statistics.correlation(a, b)


def compute_dis(*, exposures: dict[str, float], returns_by_symbol: dict[str, list[float]]) -> dict:
    """exposures: signed exposure per underlying symbol. returns_by_symbol:
    daily returns per symbol (most-recent-last), already restricted by the
    caller to the shared 60-session window.

    Returns {"status": "OK"|"INCOMPLETE"|"NO_POSITIONS", "dis": float|None,
    "weights": dict, "reason": str|None}."""
    total_abs = sum(abs(e) for e in exposures.values())
    if not exposures or total_abs == 0:
        return {"status": "NO_POSITIONS", "dis": 100.0, "weights": {}, "reason": None}

    weights = {symbol: abs(exposure) / total_abs for symbol, exposure in exposures.items()}
    symbols = list(weights.keys())

    if len(symbols) == 1:
        return {"status": "OK", "dis": 0.0, "weights": weights, "reason": None}

    hhi_corr = 0.0
    for i in symbols:
        for j in symbols:
            if i == j:
                corr = 1.0
            else:
                corr = compute_correlation(returns_by_symbol.get(i, []), returns_by_symbol.get(j, []))
                if corr is None:
                    return {
                        "status": "INCOMPLETE",
                        "dis": None,
                        "weights": weights,
                        "reason": f"Insufficient common observations for {i}/{j} (need >= {MIN_COMMON_OBSERVATIONS})",
                    }
            hhi_corr += weights[i] * weights[j] * corr

    dis = max(0.0, min(100.0, 100 * (1 - hhi_corr)))
    return {"status": "OK", "dis": dis, "weights": weights, "reason": None}
