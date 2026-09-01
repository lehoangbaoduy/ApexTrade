"""Black-Scholes pricing/Greeks — ported from frontend/js/portfolio.jsx's
bs()/normCdf()/normPdf() per Handoff §8.4's "preserve after unit
validation" condition. Spec: APEXTR-INFRA-047.

Unlike the frontend original, `r` (risk-free rate) is a required parameter,
not a hardcoded module constant — the plan requires the real FRED
short-term rate to be supplied by the caller (backend/app/pricing/options.py
in a later step of this milestone), never a hand-picked constant.

Reference values: S=100, K=100, T=1yr, r=0.05, sigma=0.20 (a standard
textbook Black-Scholes example) — call ≈ 10.4506, put ≈ 5.5735, verified
independently via put-call parity (C - P = S - K*e^(-rT)).
"""
import math

import pytest

from app.pricing.black_scholes import bs, norm_cdf, norm_pdf


def test_norm_cdf_matches_known_values():
    assert norm_cdf(0.0) == pytest.approx(0.5, abs=1e-4)
    assert norm_cdf(1.96) == pytest.approx(0.975, abs=1e-3)
    assert norm_cdf(-1.96) == pytest.approx(0.025, abs=1e-3)


def test_norm_pdf_matches_known_values():
    assert norm_pdf(0.0) == pytest.approx(0.3989423, abs=1e-6)


def test_bs_call_price_matches_reference_value():
    result = bs(S=100, K=100, T=1.0, sigma=0.20, r=0.05, option_type="call")
    assert result["price"] == pytest.approx(10.4506, abs=0.01)
    assert result["delta"] == pytest.approx(0.6368, abs=0.001)


def test_bs_put_price_matches_reference_value():
    result = bs(S=100, K=100, T=1.0, sigma=0.20, r=0.05, option_type="put")
    assert result["price"] == pytest.approx(5.5735, abs=0.01)
    assert result["delta"] == pytest.approx(-0.3632, abs=0.001)


def test_bs_satisfies_put_call_parity():
    call = bs(S=100, K=100, T=1.0, sigma=0.20, r=0.05, option_type="call")
    put = bs(S=100, K=100, T=1.0, sigma=0.20, r=0.05, option_type="put")
    # C - P = S - K * e^(-rT)
    expected_diff = 100 - 100 * math.exp(-0.05 * 1.0)
    assert (call["price"] - put["price"]) == pytest.approx(expected_diff, abs=0.01)


def test_bs_at_expiration_returns_intrinsic_value():
    itm_call = bs(S=110, K=100, T=0.0, sigma=0.20, r=0.05, option_type="call")
    assert itm_call["price"] == pytest.approx(10.0, abs=1e-6)
    assert itm_call["delta"] == 1

    otm_call = bs(S=90, K=100, T=0.0, sigma=0.20, r=0.05, option_type="call")
    assert otm_call["price"] == pytest.approx(0.0, abs=1e-6)
    assert otm_call["delta"] == 0


def test_bs_price_never_goes_below_one_cent():
    deep_otm = bs(S=10, K=1000, T=0.01, sigma=0.05, r=0.05, option_type="call")
    assert deep_otm["price"] >= 0.01


def test_bs_returns_all_greeks():
    result = bs(S=100, K=100, T=0.5, sigma=0.25, r=0.045, option_type="call")
    assert set(result.keys()) == {"price", "delta", "gamma", "vega", "theta"}
    assert result["gamma"] > 0
    assert result["vega"] > 0
