"""DB-level guards on the ledger tables — Spec: APEXTR-INFRA-046.

Flagged by security-reviewer during M1 review: application-level validation
in ledger/service.py is the primary defense, but a real financial ledger
should not depend on every future caller getting that validation right.
These CHECK constraints are the backstop.
"""
import pytest
from sqlalchemy import text


@pytest.mark.asyncio
async def test_ledger_accounts_cash_cannot_go_negative(db_session):
    rows = (await db_session.execute(
        text(
            "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE conrelid = 'ledger_accounts'::regclass AND contype = 'c'"
        )
    )).scalars().all()
    assert any("cash" in c and ">=" in c and "0" in c for c in rows)


@pytest.mark.asyncio
async def test_positions_status_is_constrained_to_known_values(db_session):
    rows = (await db_session.execute(
        text(
            "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE conrelid = 'positions'::regclass AND contype = 'c'"
        )
    )).scalars().all()
    assert any("OPEN" in c and "CLOSED" in c for c in rows)


@pytest.mark.asyncio
async def test_orders_status_is_constrained_to_known_values(db_session):
    rows = (await db_session.execute(
        text(
            "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE conrelid = 'orders'::regclass AND contype = 'c'"
        )
    )).scalars().all()
    assert any("PENDING" in c and "FILLED" in c and "REJECTED" in c for c in rows)


@pytest.mark.asyncio
async def test_position_legs_contracts_cannot_be_zero(db_session):
    rows = (await db_session.execute(
        text(
            "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE conrelid = 'position_legs'::regclass AND contype = 'c'"
        )
    )).scalars().all()
    assert any("contracts" in c and "0" in c for c in rows)
