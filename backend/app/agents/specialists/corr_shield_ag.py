"""Correlation Shield specialist context gathering — PRD §17.4. Spec: APEXTR-INFRA-047.

Surfaces the concentration-specific slice of the exact same real portfolio
snapshot port_risk.py uses (same shared portfolio_snapshot module) — both
specialists must never compute from two independently derived snapshots.
Flipped from PAUSED to ACTIVE this milestone — see registry.py's RISK_MODES
docstring for the flip rationale.

Unlike pos_risk/event_risk (symbol-only, external market data), this
specialist needs a real DB read, so gather_context takes the session too —
specialists/service.py's risk dispatch threads session through for this
reason.
"""
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.risk.portfolio_snapshot import get_portfolio_dis_snapshot


async def gather_context(session: AsyncSession, symbol: str) -> dict[str, Any] | None:
    snapshot = await get_portfolio_dis_snapshot(session)
    if snapshot is None:
        # A real held position with no obtainable real price data — a
        # genuine data-source failure, not an honest "no positions".
        return None

    weights = snapshot["weights"]
    max_position_weight_pct = round(max(weights.values()) * 100, 3) if weights else 0.0

    return {
        "correlation_shield_evidence_ids": ["ledger:positions", "alpaca:bars"],
        "correlation_shield_features": {
            "dis_status": snapshot["status"],
            "max_position_weight_pct": max_position_weight_pct,
        },
    }
