"""Flow specialist context gathering — real options metrics computed from
the Tradier sandbox adapter. Spec: APEXTR-INFRA-017.

flow stays PAUSED in specialists/registry.py (see FLOW_PAUSED_REASON) — this
module is built and tested but not yet wired into specialists/service.py's
active dispatch, per explicit instruction to hold off until Tradier
account-fee terms are confirmed.

Only put_call_volume_ratio, total_open_interest, and the single
highest-volume contract are ever computed or claimed — no dark-pool print,
dealer gamma exposure, or historical-baseline "unusual activity" signal is
fabricated, since none of those are derivable from a single chain snapshot.
"""
from typing import Any

from app.market.providers.tradier import get_options_chain


async def gather_context(symbol: str) -> dict[str, Any] | None:
    result = await get_options_chain(symbol)
    if not result.ok or not result.contracts:
        return None

    total_call_volume = sum(c.get("volume") or 0 for c in result.contracts if c.get("option_type") == "call")
    total_put_volume = sum(c.get("volume") or 0 for c in result.contracts if c.get("option_type") == "put")
    total_open_interest = sum(c.get("open_interest") or 0 for c in result.contracts)
    put_call_volume_ratio = total_put_volume / total_call_volume if total_call_volume else None

    highest = max(result.contracts, key=lambda c: c.get("volume") or 0)

    return {
        "flow_metrics": {
            "put_call_volume_ratio": put_call_volume_ratio,
            "total_open_interest": total_open_interest,
            "highest_volume_contract": {
                "symbol": highest.get("symbol"),
                "option_type": highest.get("option_type"),
                "strike": highest.get("strike"),
                "expiration_date": highest.get("expiration_date"),
                "volume": highest.get("volume"),
                "open_interest": highest.get("open_interest"),
            },
        }
    }
