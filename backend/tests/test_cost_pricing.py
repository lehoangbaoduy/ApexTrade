from datetime import date
from decimal import Decimal

import pytest

from app.cost.pricing import ModelPrice, PRICE_TABLE, StalePricingError, UnknownModelError, estimate_cost_usd


def test_estimate_cost_usd_known_model():
    # claude-sonnet-5 sticker rate: $3.00/MTok in, $15.00/MTok out
    cost = estimate_cost_usd("claude-sonnet-5", tokens_in=1_000_000, tokens_out=1_000_000)
    assert cost == Decimal("18.00")


def test_estimate_cost_usd_scales_with_tokens():
    cost = estimate_cost_usd("claude-sonnet-5", tokens_in=500_000, tokens_out=0)
    assert cost == Decimal("1.50")


def test_estimate_cost_usd_does_not_expire_once_intro_pricing_is_retired():
    # Regression for this spec: claude-sonnet-5 no longer carries an
    # effective_until date now that intro pricing has been replaced by the
    # sticker rate, so it must price correctly on any future date.
    assert PRICE_TABLE["claude-sonnet-5"].effective_until is None


def test_estimate_cost_usd_zero_tokens_is_zero():
    cost = estimate_cost_usd("claude-haiku-4-5", tokens_in=0, tokens_out=0)
    assert cost == Decimal("0")


def test_estimate_cost_usd_unknown_model_raises():
    with pytest.raises(UnknownModelError):
        estimate_cost_usd("gpt-unknown", tokens_in=100, tokens_out=100)


def test_estimate_cost_usd_result_is_quantized_to_four_decimal_places():
    # Regression (code review): must match the DB columns' Numeric(10, 4)
    # exactly, so a cap comparison and a DB-summed total never disagree
    # purely from differing precision.
    cost = estimate_cost_usd("claude-sonnet-5", tokens_in=123, tokens_out=456)
    assert cost == cost.quantize(Decimal("0.0001"))


def test_estimate_cost_usd_raises_once_a_price_entry_expires(monkeypatch):
    # Regression (code review): an expired introductory price must fail
    # loudly, not silently under-bill the real spend.
    monkeypatch.setitem(
        PRICE_TABLE,
        "claude-sonnet-5",
        ModelPrice(Decimal("2.00"), Decimal("10.00"), effective_until=date(2020, 1, 1)),
    )

    with pytest.raises(StalePricingError):
        estimate_cost_usd("claude-sonnet-5", tokens_in=100, tokens_out=100)


def test_estimate_cost_usd_still_works_for_a_model_with_no_expiry():
    # claude-opus-5 has no effective_until in the real table — must not
    # raise just because it lacks an expiry date.
    cost = estimate_cost_usd("claude-opus-5", tokens_in=1_000_000, tokens_out=0)
    assert cost == Decimal("5.0000")
