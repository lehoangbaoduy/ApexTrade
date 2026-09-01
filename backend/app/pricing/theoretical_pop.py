"""Theoretical probability-of-profit — PRD §13.7 (FR-1310). Spec: APEXTR-INFRA-047.

Deterministic and strategy-aware: builds the exact terminal profit/loss
function for an arbitrary combination of same-expiration option legs (plus
an optional single equity leg, for covered-call/protective-put/collar-style
strategies), finds where it crosses zero, and integrates the Black-Scholes
risk-neutral lognormal distribution of the terminal price over the
profitable region(s). This covers every strategy in PRD §16.5's 15-strategy
catalog — all single-expiration combinations of equity + option legs.

`leg_pnl(S_T) = contracts * 100 * (intrinsic(S_T) - avg_cost)` deliberately
matches `app.ledger.service.close_position`'s realized_pnl formula
(proceeds - cost_basis) exactly, applied at the terminal price — this is
the same P&L definition the ledger will actually realize at expiration
settlement (Phase 4 M6), not an independent one invented for this module.

The terminal payoff is piecewise-linear in S_T with corners only at each
leg's strike (intrinsic value is itself piecewise-linear with one corner),
so the zero-crossings of total P&L can be found exactly via linear
interpolation within each interval between consecutive strikes — no
numerical root-finding or Monte Carlo needed.
"""
import math

from app.pricing.black_scholes import norm_cdf


def _intrinsic(right: str, strike: float, s: float) -> float:
    return max(0.0, s - strike) if right == "CALL" else max(0.0, strike - s)


def _net_pnl(legs: list[dict], equity_leg: dict | None, s: float) -> float:
    total = 0.0
    for leg in legs:
        total += leg["contracts"] * 100 * (_intrinsic(leg["right"], leg["strike"], s) - leg["avg_cost"])
    if equity_leg is not None:
        total += equity_leg["quantity"] * (s - equity_leg["avg_cost"])
    return total


def _slope_beyond_max_strike(legs: list[dict], equity_leg: dict | None) -> float:
    """d(net_pnl)/dS for S beyond every strike — puts contribute 0 there
    (intrinsic value is flat at 0), calls contribute their full delta-1
    slope, equity contributes its share count."""
    slope = sum(leg["contracts"] * 100 for leg in legs if leg["right"] == "CALL")
    if equity_leg is not None:
        slope += equity_leg["quantity"]
    return slope


def _lognormal_cdf(x: float, spot: float, r: float, sigma: float, t_years: float) -> float:
    """P(S_T <= x) under the Black-Scholes risk-neutral lognormal terminal
    distribution. x <= 0 has zero probability (a real price can't be <= 0)."""
    if x <= 0:
        return 0.0
    d = (math.log(x / spot) - (r - 0.5 * sigma * sigma) * t_years) / (sigma * math.sqrt(t_years))
    return norm_cdf(d)


def compute_theoretical_pop(
    *,
    legs: list[dict],
    spot: float,
    r: float,
    sigma: float,
    days_to_expiry: float,
    equity_leg: dict | None = None,
) -> float:
    t_years = days_to_expiry / 365.0
    strikes = sorted({leg["strike"] for leg in legs})
    breakpoints = [0.0] + strikes

    profit_probability = 0.0

    for i in range(len(breakpoints) - 1):
        a, b = breakpoints[i], breakpoints[i + 1]
        pnl_a = _net_pnl(legs, equity_leg, a)
        pnl_b = _net_pnl(legs, equity_leg, b)

        if (pnl_a >= 0) == (pnl_b >= 0):
            if pnl_a >= 0 and pnl_b >= 0:
                profit_probability += _lognormal_cdf(b, spot, r, sigma, t_years) - _lognormal_cdf(a, spot, r, sigma, t_years)
            continue

        # Linear interpolation for the exact zero-crossing — valid because
        # net_pnl is exactly linear within (a, b) (no strike lies strictly
        # inside this interval by construction).
        crossing = a + (0 - pnl_a) / (pnl_b - pnl_a) * (b - a)
        profit_a, profit_b = (a, crossing) if pnl_a >= 0 else (crossing, b)
        profit_probability += _lognormal_cdf(profit_b, spot, r, sigma, t_years) - _lognormal_cdf(profit_a, spot, r, sigma, t_years)

    # The final ray [max_strike, +inf): net_pnl is linear with the slope
    # computed above, so at most one more crossing can exist on this ray.
    last = breakpoints[-1]
    pnl_last = _net_pnl(legs, equity_leg, last)
    slope = _slope_beyond_max_strike(legs, equity_leg)
    tail_probability_above = 1 - _lognormal_cdf(last, spot, r, sigma, t_years)

    if slope == 0:
        if pnl_last >= 0:
            profit_probability += tail_probability_above
    else:
        crossing = last - pnl_last / slope
        if crossing <= last:
            # No real crossing on this ray — it's already fully one sign.
            if pnl_last >= 0:
                profit_probability += tail_probability_above
        elif slope > 0:
            # Loss on (last, crossing), profit on (crossing, +inf).
            profit_probability += 1 - _lognormal_cdf(crossing, spot, r, sigma, t_years)
        else:
            # Profit on (last, crossing), loss on (crossing, +inf).
            profit_probability += _lognormal_cdf(crossing, spot, r, sigma, t_years) - _lognormal_cdf(last, spot, r, sigma, t_years)

    return max(0.0, min(1.0, profit_probability))
