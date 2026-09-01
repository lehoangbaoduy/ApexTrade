"""Shared paper ledger service — PRD §16.1/§16.2/§16.5. Spec: APEXTR-INFRA-046.

`open_position` is the single write path for both equities and multi-leg
options: it debits `LedgerAccount.cash` by the real net premium (equities:
quantity * avg_cost; options: sum of contracts * 100 * avg_cost across legs,
so a short leg's negative `contracts` naturally credits cash) and is
idempotent on `Order.client_order_id` — a retried commit with the same id
returns the already-filled order's position; a retry against an order that
was previously REJECTED (or is still PENDING) raises a clear ValueError
instead of re-attempting an INSERT that would hit the real DB uniqueness
constraint on client_order_id and surface as an unhandled IntegrityError
(flagged by security-reviewer during M1 review).

Cash debit/credit is applied via a single atomic `UPDATE ... WHERE`
statement, not a Python-side read-then-write on a fetched ORM object —
under concurrent calls, two ORM-side `ledger.cash -= x` writes from stale
reads would silently lose one of the updates (a classic lost-update race,
also flagged by security-reviewer). The `cash >= net_cost` predicate in the
debit's WHERE clause makes the insufficient-funds check itself race-free:
Postgres row-locks the row for the UPDATE, so a losing concurrent caller
re-evaluates the predicate against the post-update balance, not a stale
read. `ledger_accounts.cash >= 0` is enforced again at the DB level (see
the migration) as a backstop against any future caller that bypasses this
service function.

`net_liq` is deliberately just cash + open-position cost basis in M1 — no
live pricing feed exists until Phase 4 M2, so marking positions to a market
value here would be exactly the fabrication NFR-0001 forbids. M2/M6 extend
this once real quotes exist.
"""
import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.ledger.models import LEDGER_ACCOUNT_SINGLETON_ID, LedgerAccount, Order, Position, PositionLeg

STARTING_NAV = 100000.00


async def get_or_create_ledger(session: AsyncSession) -> LedgerAccount:
    ledger = await session.get(LedgerAccount, LEDGER_ACCOUNT_SINGLETON_ID)
    if ledger is not None:
        return ledger

    now = datetime.now(UTC)
    ledger = LedgerAccount(
        id=LEDGER_ACCOUNT_SINGLETON_ID,
        cash=STARTING_NAV,
        starting_nav=STARTING_NAV,
        created_at=now,
        updated_at=now,
    )
    session.add(ledger)
    await session.commit()
    await session.refresh(ledger)
    return ledger


def _leg_net_cost(legs: list[dict]) -> float:
    return sum(leg["contracts"] * 100 * leg["avg_cost"] for leg in legs)


def _validate_open_position_inputs(quantity: float | None, avg_cost: float | None, legs: list[dict] | None) -> None:
    if quantity is not None and quantity < 0:
        raise ValueError(f"quantity must be non-negative, got {quantity}")
    if avg_cost is not None and avg_cost < 0:
        raise ValueError(f"avg_cost must be non-negative, got {avg_cost}")
    if legs:
        for i, leg in enumerate(legs):
            if leg["avg_cost"] < 0:
                raise ValueError(f"legs[{i}].avg_cost must be non-negative, got {leg['avg_cost']}")
            if leg["contracts"] == 0:
                raise ValueError(f"legs[{i}].contracts cannot be zero")


async def open_position(
    session: AsyncSession,
    *,
    client_order_id: str,
    instrument_type: str,
    symbol: str,
    quantity: float | None = None,
    avg_cost: float | None = None,
    legs: list[dict] | None = None,
    originating_run_id: uuid.UUID | None = None,
    originating_recommendation_id: uuid.UUID | None = None,
) -> Position:
    _validate_open_position_inputs(quantity, avg_cost, legs)

    existing_order = (
        await session.execute(select(Order).where(Order.client_order_id == client_order_id))
    ).scalar_one_or_none()
    if existing_order is not None:
        if existing_order.status == "FILLED" and existing_order.position_id is not None:
            return await session.get(Position, existing_order.position_id)
        # A prior attempt with this same client_order_id already exists and
        # was not filled (REJECTED, or still PENDING) — never re-attempt the
        # INSERT below, which would hit uq_orders_client_order_id and raise
        # an unhandled IntegrityError instead of an honest ValueError.
        # Deliberately does not echo existing_order.rejection_reason here —
        # that field can contain the exact cash balance (see the REJECTED
        # branch below), and this exception is the kind of thing a future
        # REST endpoint could surface directly to a caller.
        raise ValueError(f"Order {client_order_id!r} already exists with status {existing_order.status}")

    net_cost = _leg_net_cost(legs) if legs else (quantity or 0) * (avg_cost or 0)

    ledger = await get_or_create_ledger(session)
    now = datetime.now(UTC)

    debit_result = await session.execute(
        update(LedgerAccount)
        .where(LedgerAccount.id == LEDGER_ACCOUNT_SINGLETON_ID, LedgerAccount.cash >= net_cost)
        .values(cash=LedgerAccount.cash - net_cost, updated_at=now)
    )
    if debit_result.rowcount == 0:
        order = Order(
            id=uuid.uuid4(),
            client_order_id=client_order_id,
            instrument_type=instrument_type,
            symbol=symbol,
            status="REJECTED",
            rejection_reason=f"Insufficient cash: required {net_cost:.2f}, available {ledger.cash:.2f}",
            position_id=None,
            originating_run_id=originating_run_id,
            originating_recommendation_id=originating_recommendation_id,
            filled_at=None,
            created_at=now,
            updated_at=now,
        )
        session.add(order)
        await session.commit()
        raise ValueError("Insufficient cash for this order")

    position = Position(
        id=uuid.uuid4(),
        instrument_type=instrument_type,
        symbol=symbol,
        status="OPEN",
        quantity=quantity,
        avg_cost=avg_cost,
        realized_pnl=None,
        closed_at=None,
        originating_run_id=originating_run_id,
        originating_recommendation_id=originating_recommendation_id,
        opened_at=now,
        created_at=now,
        updated_at=now,
    )
    session.add(position)
    await session.flush()

    if legs:
        for leg in legs:
            session.add(PositionLeg(
                id=uuid.uuid4(),
                position_id=position.id,
                strike=leg["strike"],
                expiration=leg["expiration"],
                right=leg["right"],
                contracts=leg["contracts"],
                avg_cost=leg["avg_cost"],
                created_at=now,
                updated_at=now,
            ))

    order = Order(
        id=uuid.uuid4(),
        client_order_id=client_order_id,
        instrument_type=instrument_type,
        symbol=symbol,
        status="FILLED",
        rejection_reason=None,
        position_id=position.id,
        originating_run_id=originating_run_id,
        originating_recommendation_id=originating_recommendation_id,
        filled_at=now,
        created_at=now,
        updated_at=now,
    )
    session.add(order)

    await session.commit()
    await session.refresh(position)
    # The debit above was a raw Core UPDATE, which does not update the
    # identity-mapped `ledger` object's in-memory attributes — refresh it so
    # any later session.get(LedgerAccount, ...) in this same session (e.g. a
    # caller checking cash_available right after) sees the real post-debit
    # balance instead of a stale pre-debit one.
    await session.refresh(ledger)
    return position


def _position_cost_basis_sync(position: Position, legs: list[PositionLeg]) -> float:
    if position.instrument_type == "EQUITY":
        return (position.quantity or 0) * (position.avg_cost or 0)
    return sum(leg.contracts * 100 * leg.avg_cost for leg in legs)


async def close_position(session: AsyncSession, *, position_id: uuid.UUID, proceeds: float) -> Position:
    if proceeds < 0:
        raise ValueError(f"proceeds must be non-negative, got {proceeds}")

    position = await session.get(Position, position_id)
    if position is None:
        raise ValueError(f"Position {position_id} not found")
    if position.status == "CLOSED":
        raise ValueError(f"Position {position_id} is already closed")

    legs: list[PositionLeg] = []
    if position.instrument_type != "EQUITY":
        legs = (
            await session.execute(select(PositionLeg).where(PositionLeg.position_id == position_id))
        ).scalars().all()
    cost_basis = _position_cost_basis_sync(position, legs)

    now = datetime.now(UTC)
    position.status = "CLOSED"
    position.closed_at = now
    position.realized_pnl = proceeds - cost_basis
    position.updated_at = now

    ledger = await get_or_create_ledger(session)
    await session.execute(
        update(LedgerAccount)
        .where(LedgerAccount.id == LEDGER_ACCOUNT_SINGLETON_ID)
        .values(cash=LedgerAccount.cash + proceeds, updated_at=now)
    )

    await session.commit()
    await session.refresh(position)
    await session.refresh(ledger)
    return position


async def cash_available(session: AsyncSession) -> float:
    ledger = await get_or_create_ledger(session)
    return ledger.cash


async def net_liq(session: AsyncSession) -> float:
    """M1 scope: cash + open-position cost basis. No live pricing feed
    exists until M2 — see module docstring."""
    ledger = await get_or_create_ledger(session)
    open_positions = (
        await session.execute(select(Position).where(Position.status == "OPEN"))
    ).scalars().all()

    cost_basis_total = 0.0
    for position in open_positions:
        legs: list[PositionLeg] = []
        if position.instrument_type != "EQUITY":
            legs = (
                await session.execute(select(PositionLeg).where(PositionLeg.position_id == position.id))
            ).scalars().all()
        cost_basis_total += _position_cost_basis_sync(position, legs)

    return ledger.cash + cost_basis_total
