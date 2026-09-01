"""Portfolio Risk specialist context gathering — real DIS from the M1
ledger + real Alpaca bars, via the shared portfolio_snapshot module.
Spec: APEXTR-INFRA-047."""
import pytest

from app.agents.specialists.port_risk import gather_context
from app.ledger.service import get_or_create_ledger, open_position


@pytest.mark.asyncio
async def test_gather_context_reports_no_positions_honestly(db_session):
    await get_or_create_ledger(db_session)

    result = await gather_context(db_session, "AAPL")

    assert result is not None
    assert result["portfolio_risk_features"]["dis_status"] == "NO_POSITIONS"
    assert result["portfolio_risk_features"]["dis_score"] == 100.0


@pytest.mark.asyncio
async def test_gather_context_returns_none_when_snapshot_is_unavailable(db_session, monkeypatch):
    await get_or_create_ledger(db_session)
    await open_position(
        db_session, client_order_id="pr-1", instrument_type="EQUITY", symbol="AAPL", quantity=10, avg_cost=190.0,
    )

    async def fake_snapshot(session):
        return None

    monkeypatch.setattr("app.agents.specialists.port_risk.get_portfolio_dis_snapshot", fake_snapshot)

    result = await gather_context(db_session, "AAPL")

    assert result is None
