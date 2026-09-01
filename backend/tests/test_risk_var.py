"""Real historical 1-day 95% VaR — PRD §17.5. Spec: APEXTR-INFRA-047.

Historical P&L on each aligned trading day = sum over positions of
signed_exposure_i * return_i (PRD: "signed exposures used for P&L
distribution" — a short position's exposure is negative, so a negative
return on that day contributes positively to portfolio P&L, exactly as a
real short position would). VaR_95 is the magnitude of the 5th-percentile
day (linear-interpolation percentile, this project's own documented method
choice — PRD specifies the inputs, not an interpolation method), reported
as a percentage of NAV, clamped to >= 0 (a 5th-percentile day that's
actually profitable means no loss at that confidence level).
"""
import pytest

from app.risk.var import compute_var_95


def test_no_positions_returns_zero_var():
    result = compute_var_95(exposures={}, returns_by_symbol={}, nav=100000.0)

    assert result["status"] == "NO_POSITIONS"
    assert result["var_pct_nav"] == 0.0


def test_single_position_var_matches_manual_percentile_calculation():
    # 40 chronological daily returns, deliberately not pre-sorted.
    returns = [0.01, -0.03, 0.02, -0.01, 0.015, -0.025] + [0.005] * 34
    exposure = 10000.0
    nav = 100000.0

    result = compute_var_95(exposures={"AAA": exposure}, returns_by_symbol={"AAA": returns}, nav=nav)

    pnl_series = sorted(exposure * r for r in returns)
    n = len(pnl_series)
    rank = 0.05 * (n - 1)
    lower, upper = int(rank), min(int(rank) + 1, n - 1)
    frac = rank - lower
    fifth_percentile_pnl = pnl_series[lower] + frac * (pnl_series[upper] - pnl_series[lower])
    expected_var_pct_nav = max(0.0, -fifth_percentile_pnl / nav * 100)

    assert result["status"] == "OK"
    assert result["var_pct_nav"] == pytest.approx(expected_var_pct_nav, abs=1e-6)


def test_insufficient_common_observations_is_incomplete():
    result = compute_var_95(
        exposures={"AAA": 10000.0}, returns_by_symbol={"AAA": [0.01] * 39}, nav=100000.0,
    )

    assert result["status"] == "INCOMPLETE"
    assert result["var_pct_nav"] is None
    assert result["reason"] is not None


def test_var_scales_inversely_with_nav():
    returns = [0.01, -0.03, 0.02, -0.01, 0.015, -0.025] + [0.005] * 34

    small_nav = compute_var_95(exposures={"AAA": 10000.0}, returns_by_symbol={"AAA": returns}, nav=50000.0)
    large_nav = compute_var_95(exposures={"AAA": 10000.0}, returns_by_symbol={"AAA": returns}, nav=200000.0)

    assert small_nav["var_pct_nav"] > large_nav["var_pct_nav"]


def test_short_exposure_is_mechanically_equivalent_to_negating_returns():
    # Signed exposure must actually flip the P&L contribution's sign, not
    # just scale its magnitude: -exposure * r must behave identically to
    # +exposure * (-r) for every day, since they're the same number.
    returns = [-0.02] * 35 + [0.05] * 5
    negated_returns = [-r for r in returns]

    short_result = compute_var_95(exposures={"AAA": -10000.0}, returns_by_symbol={"AAA": returns}, nav=100000.0)
    long_on_negated = compute_var_95(exposures={"AAA": 10000.0}, returns_by_symbol={"AAA": negated_returns}, nav=100000.0)

    assert short_result["var_pct_nav"] == pytest.approx(long_on_negated["var_pct_nav"])
