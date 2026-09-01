"""Real options chain builder — PRD §13.6/§13.7. Spec: APEXTR-INFRA-047.

Alpaca contracts (`get_option_contracts`) + Alpaca quotes
(`get_option_snapshots`) are primary, confirmed live and real this session.
Alpaca returns no Greeks/IV in either endpoint, so Greeks and
`theoretical_pop` are always computed here via the ported Black-Scholes
using a disclosed synthetic per-symbol volatility — this applies equally
whether the contract's *price* came from a real Alpaca quote or had to be
synthesized too. The badge distinguishes only the price source:

- `INDICATIVE_OPTIONS`: a real Alpaca bid/ask exists for this contract;
  `price` is the real mid-quote.
- `THEORETICAL`: no real Alpaca quote for this contract; `price` is also
  Black-Scholes-computed.

The real FRED short-term rate (`DGS3MO`) is a hard dependency for the
whole chain, not an optional nicety — computing Greeks/POP with a
hand-picked rate instead of reading the real one would be exactly the kind
of fabrication NFR-0001 forbids, so a FRED read failure degrades the whole
chain honestly rather than falling back to a guessed constant.
"""
import hashlib
from dataclasses import dataclass
from datetime import date, datetime

from app.market.providers.alpaca import get_option_contracts, get_option_snapshots
from app.market.providers.fred import get_series_observations
from app.pricing.black_scholes import bs
from app.pricing.theoretical_pop import compute_theoretical_pop

RISK_FREE_RATE_SERIES_ID = "DGS3MO"


@dataclass(frozen=True)
class OptionChainResult:
    ok: bool
    contracts: list[dict] | None
    degraded_reason: str | None = None


def _synthetic_base_vol(symbol: str) -> float:
    """One disclosed, deterministic synthetic volatility per ticker — PRD
    §13.6's sanctioned Black-Scholes-fallback simplification. Deterministic
    (not randomized per-call) so the same symbol always gets the same
    value; disclosed via the THEORETICAL/INDICATIVE_OPTIONS badge either
    way, never presented as a real market-implied vol."""
    digest = hashlib.sha256(symbol.encode()).hexdigest()
    fraction = int(digest[:8], 16) / 0xFFFFFFFF
    return 0.25 + fraction * 0.30  # deterministic range [0.25, 0.55]


async def _get_risk_free_rate() -> tuple[float | None, str | None]:
    result = await get_series_observations(RISK_FREE_RATE_SERIES_ID)
    if not result.ok:
        return None, f"FRED short-term rate unavailable: {result.degraded_reason}"

    for observation in reversed(result.observations):
        value = observation.get("value")
        if value and value != ".":
            try:
                return float(value) / 100.0, None
            except ValueError:
                continue
    return None, "FRED short-term rate series had no usable observation"


def _days_to_expiry(expiration_date: str, today: str) -> int:
    exp = datetime.strptime(expiration_date, "%Y-%m-%d").date()
    now = datetime.strptime(today, "%Y-%m-%d").date()
    return max(0, (exp - now).days)


async def build_option_chain(underlying_symbol: str, spot: float, today: str | None = None) -> OptionChainResult:
    if today is None:
        today = date.today().isoformat()

    contracts_result = await get_option_contracts(underlying_symbol)
    if not contracts_result.ok:
        return OptionChainResult(False, None, contracts_result.degraded_reason)

    rate, rate_error = await _get_risk_free_rate()
    if rate is None:
        return OptionChainResult(False, None, rate_error)

    snapshots_result = await get_option_snapshots(underlying_symbol)
    snapshots = snapshots_result.snapshots if snapshots_result.ok else {}

    sigma = _synthetic_base_vol(underlying_symbol)
    quotes = []

    for contract in contracts_result.contracts:
        symbol = contract["symbol"]
        strike = float(contract["strike_price"])
        right = contract["type"].upper()
        expiration = contract["expiration_date"]
        days_to_expiry = _days_to_expiry(expiration, today)
        t_years = days_to_expiry / 365.0

        greeks = bs(S=spot, K=strike, T=t_years, sigma=sigma, r=rate, option_type=right.lower())
        pop = compute_theoretical_pop(
            legs=[{"strike": strike, "right": right, "contracts": 1, "avg_cost": greeks["price"]}],
            spot=spot, r=rate, sigma=sigma, days_to_expiry=max(days_to_expiry, 1),
        )

        snapshot = snapshots.get(symbol)
        quote = snapshot.get("latestQuote") if snapshot else None
        bid = quote.get("bp") if quote else None
        ask = quote.get("ap") if quote else None

        if bid is not None and ask is not None:
            badge = "INDICATIVE_OPTIONS"
            price = (bid + ask) / 2
        else:
            badge = "THEORETICAL"
            price = greeks["price"]

        quotes.append({
            "symbol": symbol,
            "strike": strike,
            "right": right,
            "expiration": expiration,
            "days_to_expiry": days_to_expiry,
            "bid": bid,
            "ask": ask,
            "price": price,
            "badge": badge,
            "delta": greeks["delta"],
            "gamma": greeks["gamma"],
            "vega": greeks["vega"],
            "theta": greeks["theta"],
            "theoretical_pop": pop,
        })

    return OptionChainResult(True, quotes)
