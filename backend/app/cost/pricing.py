from dataclasses import dataclass
from datetime import date
from decimal import Decimal

# NFR-3400: provider prices are operational configuration, not finance-logic
# constants — kept in this one small, clearly-labelled data module so a
# pricing change is an edit here, not a change to CostService's logic.
#
# Verified against the current published Anthropic pricing (checked
# 2026-08-23) and this environment's own model listing — claude-sonnet-5,
# claude-opus-5, claude-haiku-4-5, and claude-fable-5 are all real, current
# Claude API model IDs.

PRICE_PRECISION = Decimal("0.0001")  # matches the DB columns' Numeric(10, 4)


@dataclass(frozen=True)
class ModelPrice:
    input_price_per_million_usd: Decimal
    output_price_per_million_usd: Decimal
    # Set only for a price that is scheduled to change on a known date (e.g.
    # introductory pricing) — None means "no known expiry".
    effective_until: date | None = None


PRICE_TABLE: dict[str, ModelPrice] = {
    # Introductory price; expires 2026-08-31, after which the sticker price
    # is $3.00/$15.00 per MTok. estimate_cost_usd() below refuses to price
    # this model past its expiry rather than silently under-billing.
    "claude-sonnet-5": ModelPrice(Decimal("2.00"), Decimal("10.00"), effective_until=date(2026, 8, 31)),
    "claude-opus-5": ModelPrice(Decimal("5.00"), Decimal("25.00")),
    "claude-haiku-4-5": ModelPrice(Decimal("1.00"), Decimal("5.00")),
    "claude-fable-5": ModelPrice(Decimal("10.00"), Decimal("50.00")),
}


class UnknownModelError(ValueError):
    pass


class StalePricingError(ValueError):
    """Raised instead of silently under/over-billing once a price entry's
    known expiry date has passed — the same fail-visibly posture used
    everywhere else in this codebase (degraded provider results, closed
    eligibility checks) rather than a quiet wrong number."""


def estimate_cost_usd(model: str, tokens_in: int, tokens_out: int) -> Decimal:
    if model not in PRICE_TABLE:
        raise UnknownModelError(f"no price configured for model '{model}'")

    price = PRICE_TABLE[model]
    if price.effective_until is not None and date.today() > price.effective_until:
        raise StalePricingError(
            f"price for '{model}' expired on {price.effective_until} — update app/cost/pricing.py "
            "with the current published rate before estimating cost for this model"
        )

    million = Decimal(1_000_000)
    cost = (Decimal(tokens_in) / million * price.input_price_per_million_usd) + (
        Decimal(tokens_out) / million * price.output_price_per_million_usd
    )
    return cost.quantize(PRICE_PRECISION)
