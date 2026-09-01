"""Phase 4 M1: shared paper ledger data model. Spec: APEXTR-INFRA-046.

Covers the foundational ledger every later Phase 4 milestone (real DIS/VaR,
post-construction validation, CIO's actionable path, execution) builds on:
a singleton $100,000 account, idempotent order commit for both equities and
multi-leg options, and the outcome-linkage fields Phase 6's Post-Trade
Auditor will need.
"""
import uuid
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from app.ledger.models import LEDGER_ACCOUNT_SINGLETON_ID, LedgerAccount, Order, Position, PositionLeg
from app.ledger.service import (
    cash_available,
    close_position,
    get_or_create_ledger,
    net_liq,
    open_position,
)


@pytest.mark.asyncio
async def test_get_or_create_ledger_starts_at_100k_singleton(db_session):
    ledger = await get_or_create_ledger(db_session)

    assert ledger.id == LEDGER_ACCOUNT_SINGLETON_ID
    assert ledger.starting_nav == pytest.approx(100000.00)
    assert ledger.cash == pytest.approx(100000.00)

    # A second call must return the same row, not create another.
    again = await get_or_create_ledger(db_session)
    assert again.id == ledger.id
    result = await db_session.execute(select(LedgerAccount))
    assert len(result.scalars().all()) == 1


@pytest.mark.asyncio
async def test_open_position_equity_debits_cash_and_creates_open_position(db_session):
    await get_or_create_ledger(db_session)

    position = await open_position(
        db_session,
        client_order_id="order-eq-1",
        instrument_type="EQUITY",
        symbol="AAPL",
        quantity=10,
        avg_cost=190.0,
    )

    assert position.status == "OPEN"
    assert position.symbol == "AAPL"
    assert position.quantity == 10
    assert position.closed_at is None
    assert position.realized_pnl is None

    ledger = await get_or_create_ledger(db_session)
    assert ledger.cash == pytest.approx(100000.00 - 10 * 190.0)

    order = (
        await db_session.execute(select(Order).where(Order.client_order_id == "order-eq-1"))
    ).scalar_one()
    assert order.status == "FILLED"


@pytest.mark.asyncio
async def test_open_position_multileg_option_creates_legs_and_nets_premium(db_session):
    await get_or_create_ledger(db_session)

    position = await open_position(
        db_session,
        client_order_id="order-opt-1",
        instrument_type="OPTION",
        symbol="AAPL",
        legs=[
            # Long call debit-spread style: buy 1 contract at 5.00, sell 1 at 2.00.
            {"strike": 190.0, "expiration": date(2026, 9, 18), "right": "CALL", "contracts": 1, "avg_cost": 5.00},
            {"strike": 200.0, "expiration": date(2026, 9, 18), "right": "CALL", "contracts": -1, "avg_cost": 2.00},
        ],
    )

    assert position.status == "OPEN"
    assert position.instrument_type == "OPTION"

    legs = (
        await db_session.execute(select(PositionLeg).where(PositionLeg.position_id == position.id))
    ).scalars().all()
    assert len(legs) == 2

    # Net debit = (1 * 100 * 5.00) - (1 * 100 * 2.00) = 300.00
    ledger = await get_or_create_ledger(db_session)
    assert ledger.cash == pytest.approx(100000.00 - 300.00)


@pytest.mark.asyncio
async def test_open_position_records_originating_run_and_recommendation(db_session):
    from datetime import UTC, datetime

    from app.pipeline.models import CioRecommendation, PipelineRun

    await get_or_create_ledger(db_session)
    now = datetime.now(UTC)
    run = PipelineRun(
        id=uuid.uuid4(), symbol="AAPL", source="manual", status="COMPLETED", config_revision=1,
        market_snapshot_id=None, joined_run_id=None, user_id=None,
        started_at=now, completed_at=now, created_at=now, updated_at=now,
    )
    db_session.add(run)
    await db_session.flush()
    rec = CioRecommendation(
        id=uuid.uuid4(), run_id=run.id, symbol="AAPL", decision="BUY", instrument="EQUITY",
        candidate=None, confidence=70, thesis="test", director_contributions=[],
        supporting_evidence_ids=[], contradicting_evidence_ids=[], risk_summary=None,
        invalidation_conditions=[], exit_triggers=[], market_snapshot_id=None,
        actionable=True, stage_coverage={}, generated_at=now, valid_until=None,
        created_at=now, updated_at=now,
    )
    db_session.add(rec)
    await db_session.flush()

    position = await open_position(
        db_session, client_order_id="order-linked-1", instrument_type="EQUITY",
        symbol="AAPL", quantity=1, avg_cost=190.0,
        originating_run_id=run.id, originating_recommendation_id=rec.id,
    )

    assert position.originating_run_id == run.id
    assert position.originating_recommendation_id == rec.id


@pytest.mark.asyncio
async def test_open_position_same_client_order_id_is_idempotent(db_session):
    await get_or_create_ledger(db_session)

    first = await open_position(
        db_session, client_order_id="order-idem-1", instrument_type="EQUITY",
        symbol="MSFT", quantity=5, avg_cost=400.0,
    )
    second = await open_position(
        db_session, client_order_id="order-idem-1", instrument_type="EQUITY",
        symbol="MSFT", quantity=5, avg_cost=400.0,
    )

    assert second.id == first.id
    ledger = await get_or_create_ledger(db_session)
    # Cash must only be debited once, not twice.
    assert ledger.cash == pytest.approx(100000.00 - 5 * 400.0)
    positions = (await db_session.execute(select(Position))).scalars().all()
    assert len(positions) == 1


@pytest.mark.asyncio
async def test_open_position_insufficient_cash_rejects_order_and_creates_no_position(db_session):
    await get_or_create_ledger(db_session)

    with pytest.raises(ValueError, match="[Ii]nsufficient cash"):
        await open_position(
            db_session, client_order_id="order-toobig-1", instrument_type="EQUITY",
            symbol="BRK.A", quantity=100, avg_cost=500000.0,
        )

    ledger = await get_or_create_ledger(db_session)
    assert ledger.cash == pytest.approx(100000.00)
    order = (
        await db_session.execute(select(Order).where(Order.client_order_id == "order-toobig-1"))
    ).scalar_one()
    assert order.status == "REJECTED"
    assert order.rejection_reason is not None
    positions = (await db_session.execute(select(Position))).scalars().all()
    assert len(positions) == 0


@pytest.mark.asyncio
async def test_open_position_retry_after_rejection_raises_value_error_not_integrity_error(db_session):
    await get_or_create_ledger(db_session)

    with pytest.raises(ValueError, match="[Ii]nsufficient cash"):
        await open_position(
            db_session, client_order_id="order-retry-1", instrument_type="EQUITY",
            symbol="BRK.A", quantity=100, avg_cost=500000.0,
        )

    # Retrying the same client_order_id (e.g. an at-least-once caller) must
    # raise the same honest ValueError again, never an unhandled
    # IntegrityError from a second INSERT hitting the client_order_id
    # uniqueness constraint.
    with pytest.raises(ValueError, match="already") as excinfo:
        await open_position(
            db_session, client_order_id="order-retry-1", instrument_type="EQUITY",
            symbol="BRK.A", quantity=100, avg_cost=500000.0,
        )
    # Must not echo the stored rejection_reason, which carries the exact
    # cash balance — a future REST endpoint could surface this exception
    # text directly to a caller.
    assert "100000" not in str(excinfo.value)
    assert "50000000" not in str(excinfo.value)


@pytest.mark.asyncio
async def test_open_position_rejects_negative_quantity(db_session):
    await get_or_create_ledger(db_session)

    with pytest.raises(ValueError, match="non-negative"):
        await open_position(
            db_session, client_order_id="order-negqty-1", instrument_type="EQUITY",
            symbol="AAPL", quantity=-10, avg_cost=190.0,
        )

    ledger = await get_or_create_ledger(db_session)
    assert ledger.cash == pytest.approx(100000.00)


@pytest.mark.asyncio
async def test_open_position_rejects_negative_avg_cost(db_session):
    await get_or_create_ledger(db_session)

    with pytest.raises(ValueError, match="non-negative"):
        await open_position(
            db_session, client_order_id="order-negcost-1", instrument_type="EQUITY",
            symbol="AAPL", quantity=10, avg_cost=-190.0,
        )


@pytest.mark.asyncio
async def test_open_position_rejects_negative_leg_avg_cost(db_session):
    await get_or_create_ledger(db_session)

    with pytest.raises(ValueError, match="non-negative"):
        await open_position(
            db_session, client_order_id="order-negleg-1", instrument_type="OPTION",
            symbol="AAPL",
            legs=[{"strike": 190.0, "expiration": date(2026, 9, 18), "right": "CALL", "contracts": 1, "avg_cost": -5.00}],
        )


@pytest.mark.asyncio
async def test_open_position_rejects_zero_contracts_leg(db_session):
    await get_or_create_ledger(db_session)

    with pytest.raises(ValueError, match="contracts"):
        await open_position(
            db_session, client_order_id="order-zeroleg-1", instrument_type="OPTION",
            symbol="AAPL",
            legs=[{"strike": 190.0, "expiration": date(2026, 9, 18), "right": "CALL", "contracts": 0, "avg_cost": 5.00}],
        )


@pytest.mark.asyncio
async def test_close_position_raises_on_nonexistent_position(db_session):
    await get_or_create_ledger(db_session)

    with pytest.raises(ValueError, match="not found"):
        await close_position(db_session, position_id=uuid.uuid4(), proceeds=100.0)


@pytest.mark.asyncio
async def test_close_position_raises_when_already_closed(db_session):
    await get_or_create_ledger(db_session)
    position = await open_position(
        db_session, client_order_id="order-doubleclose-1", instrument_type="EQUITY",
        symbol="TSLA", quantity=2, avg_cost=250.0,
    )
    await close_position(db_session, position_id=position.id, proceeds=600.0)

    with pytest.raises(ValueError, match="already closed"):
        await close_position(db_session, position_id=position.id, proceeds=600.0)

    ledger = await get_or_create_ledger(db_session)
    # The second close attempt must not credit proceeds a second time.
    assert ledger.cash == pytest.approx(100000.00 - 500.0 + 600.0)


@pytest.mark.asyncio
async def test_close_position_rejects_negative_proceeds(db_session):
    await get_or_create_ledger(db_session)
    position = await open_position(
        db_session, client_order_id="order-negproceeds-1", instrument_type="EQUITY",
        symbol="TSLA", quantity=2, avg_cost=250.0,
    )

    with pytest.raises(ValueError, match="non-negative"):
        await close_position(db_session, position_id=position.id, proceeds=-600.0)


@pytest.mark.asyncio
async def test_close_position_credits_cash_and_records_realized_pnl(db_session):
    await get_or_create_ledger(db_session)
    position = await open_position(
        db_session, client_order_id="order-close-1", instrument_type="EQUITY",
        symbol="TSLA", quantity=2, avg_cost=250.0,
    )

    closed = await close_position(db_session, position_id=position.id, proceeds=600.0)

    assert closed.status == "CLOSED"
    assert closed.closed_at is not None
    # Cost basis was 2 * 250.0 = 500.0; proceeds 600.0 -> realized_pnl = 100.0
    assert closed.realized_pnl == pytest.approx(100.0)

    ledger = await get_or_create_ledger(db_session)
    # Cash after open: 100000 - 500 = 99500. Close credits back proceeds: +600.
    assert ledger.cash == pytest.approx(100000.00 - 500.0 + 600.0)


@pytest.mark.asyncio
async def test_net_liq_and_cash_available_reflect_ledger_state(db_session):
    await get_or_create_ledger(db_session)
    await open_position(
        db_session, client_order_id="order-navcheck-1", instrument_type="EQUITY",
        symbol="NVDA", quantity=3, avg_cost=120.0,
    )

    available = await cash_available(db_session)
    liq = await net_liq(db_session)

    assert available == pytest.approx(100000.00 - 3 * 120.0)
    # M1 scope: net_liq is cash + open-position cost basis (no live pricing
    # feed exists until M2) — not a fabricated mark-to-market value.
    assert liq == pytest.approx(100000.00)
