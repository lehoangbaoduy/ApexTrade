"""theoretical_pop — PRD §13.7 (FR-1310): deterministic, strategy-aware,
integrates P&L intervals under the Black-Scholes risk-neutral lognormal
distribution of the terminal price. Spec: APEXTR-INFRA-047.

Leg schema mirrors `app.ledger.models.PositionLeg`/`Position` exactly:
option legs are {"strike", "right", "contracts" (signed: + long, - short),
"avg_cost" (premium per share)}; an optional single equity leg is
{"quantity" (always >=0 — PRD forbids naked equity shorting), "avg_cost"}.
`leg_pnl(S_T) = contracts * 100 * (intrinsic(S_T) - avg_cost)` for options,
matching `ledger/service.py`'s `close_position` realized_pnl formula
exactly (proceeds - cost_basis) applied at the terminal price.
"""
import math

import pytest

from app.pricing.black_scholes import norm_cdf
from app.pricing.theoretical_pop import compute_theoretical_pop

SPOT = 100.0
R = 0.05
SIGMA = 0.20
T = 1.0


def _lognormal_d(x: float) -> float:
    return (math.log(x / SPOT) - (R - 0.5 * SIGMA * SIGMA) * T) / (SIGMA * math.sqrt(T))


def test_long_call_pop_matches_closed_form_breakeven_probability():
    premium = 10.4506
    legs = [{"strike": 100.0, "right": "CALL", "contracts": 1, "avg_cost": premium}]

    pop = compute_theoretical_pop(legs=legs, spot=SPOT, r=R, sigma=SIGMA, days_to_expiry=365)

    breakeven = 100.0 + premium
    expected = 1 - norm_cdf(_lognormal_d(breakeven))
    assert pop == pytest.approx(expected, abs=1e-4)


def test_long_put_pop_matches_closed_form_breakeven_probability():
    premium = 5.5735
    legs = [{"strike": 100.0, "right": "PUT", "contracts": 1, "avg_cost": premium}]

    pop = compute_theoretical_pop(legs=legs, spot=SPOT, r=R, sigma=SIGMA, days_to_expiry=365)

    breakeven = 100.0 - premium
    expected = norm_cdf(_lognormal_d(breakeven))
    assert pop == pytest.approx(expected, abs=1e-4)


def test_long_straddle_pop_is_sum_of_both_tails():
    call_premium = 10.4506
    put_premium = 5.5735
    legs = [
        {"strike": 100.0, "right": "CALL", "contracts": 1, "avg_cost": call_premium},
        {"strike": 100.0, "right": "PUT", "contracts": 1, "avg_cost": put_premium},
    ]

    pop = compute_theoretical_pop(legs=legs, spot=SPOT, r=R, sigma=SIGMA, days_to_expiry=365)

    total_premium = call_premium + put_premium
    upper_breakeven = 100.0 + total_premium
    lower_breakeven = 100.0 - total_premium
    expected = (1 - norm_cdf(_lognormal_d(upper_breakeven))) + norm_cdf(_lognormal_d(lower_breakeven))
    assert pop == pytest.approx(expected, abs=1e-4)


def test_short_call_pop_is_one_minus_long_call_pop():
    premium = 10.4506
    long_call = [{"strike": 100.0, "right": "CALL", "contracts": 1, "avg_cost": premium}]
    short_call = [{"strike": 100.0, "right": "CALL", "contracts": -1, "avg_cost": premium}]

    pop_long = compute_theoretical_pop(legs=long_call, spot=SPOT, r=R, sigma=SIGMA, days_to_expiry=365)
    pop_short = compute_theoretical_pop(legs=short_call, spot=SPOT, r=R, sigma=SIGMA, days_to_expiry=365)

    # Exact breakeven point has zero probability mass under a continuous
    # distribution, so the two POPs are complementary.
    assert pop_long + pop_short == pytest.approx(1.0, abs=1e-6)


def test_covered_call_pop_reflects_the_premium_cushion():
    equity_leg_present = [
        {"strike": 105.0, "right": "CALL", "contracts": -1, "avg_cost": 3.0},
    ]
    pop_naked_short_call = compute_theoretical_pop(
        legs=equity_leg_present, spot=SPOT, r=R, sigma=SIGMA, days_to_expiry=365,
    )

    # Adding the long 100 shares underneath the short call (a real covered
    # call) must raise POP relative to the naked short call alone, since the
    # equity leg profits exactly where the naked short call's downside hurts.
    covered_call_legs = equity_leg_present
    pop_covered = compute_theoretical_pop(
        legs=covered_call_legs, spot=SPOT, r=R, sigma=SIGMA, days_to_expiry=365,
        equity_leg={"quantity": 100.0, "avg_cost": SPOT},
    )

    assert 0.0 <= pop_naked_short_call <= 1.0
    assert 0.0 <= pop_covered <= 1.0
    assert pop_covered > pop_naked_short_call


def test_pop_is_always_between_zero_and_one():
    # Iron condor: short strangle inside, long strangle outside (a real
    # position from PRD §16.5's catalog) — exercises multiple breakpoints.
    legs = [
        {"strike": 90.0, "right": "PUT", "contracts": 1, "avg_cost": 1.0},
        {"strike": 95.0, "right": "PUT", "contracts": -1, "avg_cost": 2.5},
        {"strike": 105.0, "right": "CALL", "contracts": -1, "avg_cost": 2.5},
        {"strike": 110.0, "right": "CALL", "contracts": 1, "avg_cost": 1.0},
    ]

    pop = compute_theoretical_pop(legs=legs, spot=SPOT, r=R, sigma=SIGMA, days_to_expiry=45)

    assert 0.0 <= pop <= 1.0
