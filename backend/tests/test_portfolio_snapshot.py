"""Shared portfolio DIS snapshot for port_risk/corr_shield_ag specialists.
Spec: APEXTR-INFRA-047.

Both specialists must report derived features from the exact same real
open-position exposures and aligned Alpaca-bar returns, not two
independently (and potentially inconsistently) computed snapshots.
"""
import pytest

from app.ledger.service import get_or_create_ledger, open_position
from app.market.providers.alpaca import BarsResult
from app.risk.portfolio_snapshot import get_portfolio_dis_snapshot


def _bars(*closes_ascending):
    return BarsResult(True, [
        {"t": f"2026-01-{(i % 28) + 1:02d}T00:00:00Z", "o": c, "h": c, "l": c, "c": c, "v": 1000}
        for i, c in enumerate(closes_ascending)
    ])


@pytest.mark.asyncio
async def test_no_open_positions_returns_the_honest_no_positions_snapshot(db_session):
    await get_or_create_ledger(db_session)

    snapshot = await get_portfolio_dis_snapshot(db_session)

    assert snapshot["status"] == "NO_POSITIONS"
    assert snapshot["dis"] == 100.0


@pytest.mark.asyncio
async def test_single_open_equity_position_returns_real_zero_diversification(db_session, monkeypatch):
    await get_or_create_ledger(db_session)
    await open_position(
        db_session, client_order_id="snap-1", instrument_type="EQUITY", symbol="AAPL", quantity=10, avg_cost=190.0,
    )

    async def fake_get_bars(symbol, limit=65):
        return _bars(*[190.0 + i * 0.1 for i in range(65)])

    monkeypatch.setattr("app.risk.portfolio_snapshot.get_bars", fake_get_bars)

    snapshot = await get_portfolio_dis_snapshot(db_session)

    assert snapshot["status"] == "OK"
    assert snapshot["dis"] == 0.0
    assert list(snapshot["weights"].keys()) == ["AAPL"]


@pytest.mark.asyncio
async def test_returns_none_when_a_held_position_has_no_real_price_data(db_session, monkeypatch):
    await get_or_create_ledger(db_session)
    await open_position(
        db_session, client_order_id="snap-2", instrument_type="EQUITY", symbol="AAPL", quantity=10, avg_cost=190.0,
    )

    async def fake_get_bars(symbol, limit=65):
        return BarsResult(False, None, "Alpaca bars request failed")

    monkeypatch.setattr("app.risk.portfolio_snapshot.get_bars", fake_get_bars)

    snapshot = await get_portfolio_dis_snapshot(db_session)

    assert snapshot is None


@pytest.mark.asyncio
async def test_option_only_positions_are_excluded_from_exposure_this_milestone(db_session):
    # Scope note (dis.py docstring): option-position delta-equivalent
    # exposure integrates with M3/M4's real trade candidates. A book with
    # only an option position should behave like an empty book for now,
    # not crash or silently fabricate an equity-shaped exposure for it.
    from datetime import date

    await get_or_create_ledger(db_session)
    await open_position(
        db_session, client_order_id="snap-3", instrument_type="OPTION", symbol="AAPL",
        legs=[{"strike": 190.0, "expiration": date(2026, 9, 18), "right": "CALL", "contracts": 1, "avg_cost": 5.0}],
    )

    snapshot = await get_portfolio_dis_snapshot(db_session)

    assert snapshot["status"] == "NO_POSITIONS"
