from dataclasses import dataclass

# PRD FR-1301 / locked project decision: paper-trading equities/ETFs only —
# no crypto, forex, or volatility-index products, ever.
ALLOWED_ASSET_CLASSES = {"us_equity"}
VOLATILITY_INDEX_SYMBOL_MARKERS = ("VIX",)

# Known VIX-linked ETPs whose tickers don't literally contain "VIX" (e.g.
# ProShares' UVXY/SVXY family). Not an exhaustive universe — a defense-in-
# depth denylist alongside the substring check above, extended as needed.
KNOWN_VOLATILITY_ETP_SYMBOLS = {"UVXY", "SVXY", "VXX", "VXZ", "TVIX", "ZIV"}


@dataclass(frozen=True)
class EligibilityResult:
    eligible: bool
    reason: str


def evaluate_eligibility(symbol: str, asset_class: str | None, tradable: bool | None) -> EligibilityResult:
    """Decide whether `symbol` may enter watchlist/analysis/order flow.

    Fails CLOSED: if eligibility cannot be verified (asset_class/tradable are
    None, meaning the asset-lookup provider is degraded/unavailable), the
    symbol is rejected rather than allowed through by default (NFR-0001).
    """
    if asset_class is None or tradable is None:
        return EligibilityResult(False, "cannot verify eligibility: asset lookup provider unavailable")

    normalized = symbol.upper()
    if any(marker in normalized for marker in VOLATILITY_INDEX_SYMBOL_MARKERS) or normalized in KNOWN_VOLATILITY_ETP_SYMBOLS:
        return EligibilityResult(False, f"{symbol} is a disallowed volatility-index product")

    if asset_class not in ALLOWED_ASSET_CLASSES:
        return EligibilityResult(False, f"asset_class '{asset_class}' is not an eligible equity/ETF class")

    if not tradable:
        return EligibilityResult(False, "symbol is not currently tradable")

    return EligibilityResult(True, "eligible")
