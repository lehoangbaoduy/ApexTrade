"""Black-Scholes option pricing/Greeks. Spec: APEXTR-INFRA-047.

Ported from `frontend/js/portfolio.jsx`'s `bs()`/`normCdf()`/`normPdf()`
per Handoff §8.4 — "preserve after unit validation" (see
test_black_scholes.py's reference-value tests). The formulas are unchanged
from the frontend original (same Abramowitz-Stegun normal-CDF
approximation, same $0.01 price floor); the one deliberate difference is
`r`: the frontend hardcoded `RISK_FREE = 0.045`, but PRD/Handoff both
require the real FRED short-term Treasury rate instead of a fixed guess —
so `r` is a required parameter here, supplied by
`backend/app/pricing/options.py` from a real FRED read, never a constant
in this module.

Pure, deterministic functions — no I/O, no session, no randomness. `bs()`
is used both for real Alpaca-quoted contracts (Greeks/theoretical_pop
computed on top of a real market price) and for the fully-synthetic
THEORETICAL fallback path (price and Greeks both computed) — same math
either way, badging happens one layer up in options.py.
"""
import math


def norm_cdf(x: float) -> float:
    t = 1 / (1 + 0.2316419 * abs(x))
    d = 0.3989422804 * math.exp(-x * x / 2)
    p = d * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274))))
    return 1 - p if x > 0 else p


def norm_pdf(x: float) -> float:
    return 0.3989422804 * math.exp(-x * x / 2)


def bs(*, S: float, K: float, T: float, sigma: float, r: float, option_type: str) -> dict:
    """Per-share Black-Scholes price + Greeks. T in years."""
    is_call = option_type == "call"

    if T <= 0 or sigma <= 0:
        intrinsic = max(0.0, S - K) if is_call else max(0.0, K - S)
        delta = (1 if S > K else 0) if is_call else (-1 if S < K else 0)
        return {"price": intrinsic, "delta": delta, "gamma": 0.0, "vega": 0.0, "theta": 0.0}

    sq = math.sqrt(T)
    d1 = (math.log(S / K) + (r + sigma * sigma / 2) * T) / (sigma * sq)
    d2 = d1 - sigma * sq
    n_d1 = norm_cdf(d1)
    n_d2 = norm_cdf(d2)
    pdf = norm_pdf(d1)

    if is_call:
        price = S * n_d1 - K * math.exp(-r * T) * n_d2
        delta = n_d1
    else:
        price = K * math.exp(-r * T) * norm_cdf(-d2) - S * norm_cdf(-d1)
        delta = n_d1 - 1

    gamma = pdf / (S * sigma * sq)
    vega = S * pdf * sq / 100  # per 1 vol point
    theta = (
        -(S * pdf * sigma) / (2 * sq)
        - (1 if is_call else -1) * r * K * math.exp(-r * T) * (n_d2 if is_call else norm_cdf(-d2))
    ) / 365

    return {"price": max(0.01, price), "delta": delta, "gamma": gamma, "vega": vega, "theta": theta}
