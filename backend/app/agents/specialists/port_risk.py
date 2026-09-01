"""Portfolio Risk specialist context gathering — PRD §17.4. Spec: APEXTR-INFRA-047.

Real cross-position DIS from the M1 ledger's open EQUITY positions + real
Alpaca bars, via the shared portfolio_snapshot module (also used by
corr_shield_ag.py, so both specialists report from the exact same real
snapshot rather than two independently computed reads). Flipped from PAUSED
to ACTIVE this milestone — see registry.py's RISK_MODES docstring for the
flip rationale.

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

    return {
        "portfolio_risk_evidence_ids": ["ledger:positions", "alpaca:bars"],
        "portfolio_risk_features": {
            "dis_status": snapshot["status"],
            "dis_score": snapshot["dis"],
        },
    }
