"""Real DIS calculation — PRD §17.4. Spec: APEXTR-INFRA-047.

PRD §17.4 specifies the exposure/normalization/60-session correlation-window
inputs but not a literal closed-form scalar DIS formula. This project's own
design decision (documented in IMPLEMENTATION_PLAN.md's M2 log entry): a
correlation-adjusted Herfindahl concentration index,
`DIS = 100 * (1 - sum_i sum_j w_i * w_j * corr_ij)` — 0 for a single
fully-concentrated position or a portfolio of perfectly-correlated names,
approaching 100 for many low-correlation, evenly-weighted names.
"""
import pytest

from app.risk.dis import compute_dis


def test_no_positions_returns_fully_diversified_by_convention():
    result = compute_dis(exposures={}, returns_by_symbol={})

    assert result["status"] == "NO_POSITIONS"
    assert result["dis"] == 100.0


def test_single_position_has_zero_diversification():
    result = compute_dis(exposures={"AAPL": 10000.0}, returns_by_symbol={"AAPL": [0.01] * 40})

    assert result["status"] == "OK"
    assert result["dis"] == 0.0
    assert result["weights"] == {"AAPL": 1.0}


def test_two_equal_weighted_uncorrelated_positions_score_fifty():
    # Exactly orthogonal, zero-mean, equal-variance series -> corr == 0.
    returns_a = [1.0, -1.0] * 20
    returns_b = [1.0, 1.0, -1.0, -1.0] * 10

    result = compute_dis(
        exposures={"AAA": 5000.0, "BBB": 5000.0},
        returns_by_symbol={"AAA": returns_a, "BBB": returns_b},
    )

    assert result["status"] == "OK"
    assert result["dis"] == pytest.approx(50.0, abs=0.5)


def test_two_equal_weighted_perfectly_correlated_positions_score_zero():
    identical_returns = [float(i % 5) - 2 for i in range(40)]

    result = compute_dis(
        exposures={"AAA": 5000.0, "BBB": 5000.0},
        returns_by_symbol={"AAA": identical_returns, "BBB": identical_returns},
    )

    assert result["status"] == "OK"
    assert result["dis"] == pytest.approx(0.0, abs=0.5)


def test_insufficient_common_observations_is_incomplete_not_zero_correlation():
    result = compute_dis(
        exposures={"AAA": 5000.0, "BBB": 5000.0},
        returns_by_symbol={"AAA": [0.01] * 39, "BBB": [0.01] * 39},
    )

    assert result["status"] == "INCOMPLETE"
    assert result["dis"] is None
    assert result["reason"] is not None


def test_weights_reflect_absolute_exposure_normalized_to_one():
    result = compute_dis(
        exposures={"AAA": -3000.0, "BBB": 7000.0},  # short AAA, long BBB
        returns_by_symbol={"AAA": [0.01] * 40, "BBB": [0.02] * 40},
    )

    assert result["weights"]["AAA"] == pytest.approx(0.3)
    assert result["weights"]["BBB"] == pytest.approx(0.7)
