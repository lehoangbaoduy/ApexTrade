"""Correlation Shield specialist context gathering — surfaces the
correlation-specific slice of the same real portfolio_snapshot port_risk
uses. Spec: APEXTR-INFRA-047."""
import pytest

from app.agents.specialists.corr_shield_ag import gather_context
from app.ledger.service import get_or_create_ledger, open_position


@pytest.mark.asyncio
async def test_gather_context_reports_no_positions_honestly(db_session):
    await get_or_create_ledger(db_session)

    result = await gather_context(db_session, "AAPL")

    assert result is not None
    assert result["correlation_shield_features"]["dis_status"] == "NO_POSITIONS"
    assert result["correlation_shield_features"]["max_position_weight_pct"] == 0.0


@pytest.mark.asyncio
async def test_gather_context_returns_none_when_snapshot_is_unavailable(db_session, monkeypatch):
    await get_or_create_ledger(db_session)
    await open_position(
        db_session, client_order_id="cs-1", instrument_type="EQUITY", symbol="AAPL", quantity=10, avg_cost=190.0,
    )

    async def fake_snapshot(session):
        return None

    monkeypatch.setattr("app.agents.specialists.corr_shield_ag.get_portfolio_dis_snapshot", fake_snapshot)

    result = await gather_context(db_session, "AAPL")

    assert result is None
