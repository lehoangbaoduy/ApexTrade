import pytest

from app.market.eligibility import evaluate_eligibility


def test_us_equity_tradable_symbol_is_eligible():
    result = evaluate_eligibility("AAPL", asset_class="us_equity", tradable=True)
    assert result.eligible is True


@pytest.mark.parametrize("asset_class", ["crypto", "forex", "index"])
def test_non_equity_asset_classes_are_rejected(asset_class):
    result = evaluate_eligibility("SYM", asset_class=asset_class, tradable=True)
    assert result.eligible is False
    assert "asset_class" in result.reason


def test_non_tradable_symbol_is_rejected():
    result = evaluate_eligibility("HALTED", asset_class="us_equity", tradable=False)
    assert result.eligible is False


@pytest.mark.parametrize("symbol", ["VIX", "VIXY", "UVXY", "^VIX", "vix"])
def test_volatility_index_symbols_are_always_rejected_even_if_marked_tradable_equity(symbol):
    # Per locked project decision: no VIX/volatility-index products, ever —
    # this must hold even if Alpaca reports the ETF as a tradable us_equity.
    result = evaluate_eligibility(symbol, asset_class="us_equity", tradable=True)
    assert result.eligible is False
    assert "volatility" in result.reason.lower()


def test_eligibility_rejects_when_provider_unavailable():
    # FR-1301 / NFR-0001: if we cannot verify eligibility because the asset
    # lookup provider is degraded/unavailable, the symbol must fail CLOSED
    # (rejected), never pass through as eligible by default.
    result = evaluate_eligibility("AAPL", asset_class=None, tradable=None)
    assert result.eligible is False
    assert "cannot verify" in result.reason.lower()


@pytest.mark.parametrize(
    "asset_class,tradable",
    [
        (None, True),
        ("us_equity", None),
    ],
)
def test_eligibility_fails_closed_on_partial_provider_degradation(asset_class, tradable):
    # Regression (code review): the rejection check is an OR over both
    # fields — a future edit that mistakenly changed it to AND would let a
    # partially-degraded lookup (only one field missing) through as eligible.
    result = evaluate_eligibility("AAPL", asset_class=asset_class, tradable=tradable)
    assert result.eligible is False
    assert "cannot verify" in result.reason.lower()
