import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.settings import get_settings

from app.auth.state_machine import InvalidTransition
from app.config_.schemas import OrganizationConfigUpdate
from app.config_.service import update_org_config
from app.cost.models import LlmSpend
from app.cost.service import (
    get_budget_status,
    record_actual,
    release_reservation,
    reserve_spend,
)


@pytest.mark.asyncio
async def test_reserve_spend_creates_reserved_row_with_estimated_cost(db_session):
    result = await reserve_spend(
        db_session, purpose="copilot", model="claude-sonnet-5", estimated_tokens_in=100_000, estimated_tokens_out=50_000
    )

    assert result.ok is True
    assert result.spend.status == "reserved"
    assert result.spend.estimated_cost_usd == Decimal("1.0500")


@pytest.mark.asyncio
async def test_reserve_spend_allowed_up_to_exact_cap(db_session):
    # Default cap is $10.00 (D61). A single reservation landing exactly on
    # the cap must be allowed, not rejected by an off-by-one comparison.
    # tokens sized so estimated cost quantizes to exactly $10.00 at
    # claude-sonnet-5 rates ($3.00/$15.00 per MTok): 2,000,000 in ($6.00) +
    # 266,667 out ($4.000005, quantizes down to $4.0000).
    result = await reserve_spend(
        db_session, purpose="cio_recommendation", model="claude-sonnet-5", estimated_tokens_in=2_000_000, estimated_tokens_out=266_667
    )

    assert result.ok is True
    assert result.spend.estimated_cost_usd == Decimal("10.0000")


@pytest.mark.asyncio
async def test_reserve_spend_rejected_when_cap_would_be_exceeded(db_session):
    first = await reserve_spend(
        db_session, purpose="director_synthesis", model="claude-sonnet-5", estimated_tokens_in=2_000_000, estimated_tokens_out=266_667
    )
    assert first.ok is True

    second = await reserve_spend(
        db_session, purpose="copilot", model="claude-sonnet-5", estimated_tokens_in=1000, estimated_tokens_out=1000
    )

    assert second.ok is False
    assert second.spend is None
    assert second.reason is not None


@pytest.mark.asyncio
async def test_record_actual_completes_reservation_with_real_cost(db_session):
    reservation = await reserve_spend(
        db_session, purpose="copilot", model="claude-haiku-4-5", estimated_tokens_in=100_000, estimated_tokens_out=100_000
    )

    completed = await record_actual(db_session, reservation.spend.id, tokens_in=50_000, tokens_out=200_000)

    assert completed.status == "completed"
    assert completed.tokens_in == 50_000
    assert completed.tokens_out == 200_000
    assert completed.actual_cost_usd == Decimal("1.05")


@pytest.mark.asyncio
async def test_record_actual_stores_cache_tokens_but_does_not_price_them_yet(db_session):
    # Documented Phase 0 limitation (code review): PRD's LLMResult.cache_tokens
    # is a single combined figure, but Anthropic prices cache writes and
    # cache reads very differently (~1.25-2x vs ~0.1x base input price).
    # Pricing this accurately needs that split, unavailable until Phase 1
    # reads cache_creation_input_tokens/cache_read_input_tokens directly
    # from the Anthropic SDK response. Recording an unpriced figure is
    # honest; guessing a split would itself be fabricated data.
    reservation = await reserve_spend(
        db_session, purpose="copilot", model="claude-haiku-4-5", estimated_tokens_in=1000, estimated_tokens_out=1000
    )

    completed = await record_actual(db_session, reservation.spend.id, tokens_in=1000, tokens_out=1000, cache_tokens=500_000)

    assert completed.cache_tokens == 500_000
    # actual_cost_usd reflects only tokens_in/tokens_out, matching
    # estimate_cost_usd's own signature (no cache parameter).
    from app.cost.pricing import estimate_cost_usd

    assert completed.actual_cost_usd == estimate_cost_usd("claude-haiku-4-5", 1000, 1000)


@pytest.mark.asyncio
async def test_record_actual_falls_back_to_reserved_estimate_when_pricing_lookup_fails(db_session, monkeypatch):
    # Security-review finding (APEXTR-INFRA-021): the real tokens here are
    # already known — the real Anthropic call already happened and was
    # billed. actual_cost_usd is the ledger's authoritative, load-bearing
    # value (get_monthly_spend_usd reads it directly for 'completed' rows),
    # unlike LLMResult.estimated_cost_usd which is purely informational —
    # so a pricing-lookup failure here must never degrade to Decimal('0')
    # (that would understate real spend, the wrong direction for a safety
    # cap). Falling back to the row's own already-computed, already-counted
    # estimated_cost_usd is honest and keeps the cap-safety direction intact.
    reservation = await reserve_spend(
        db_session, purpose="director_synthesis", model="claude-sonnet-5",
        estimated_tokens_in=100_000, estimated_tokens_out=50_000,
    )

    from app.cost.pricing import StalePricingError

    def fake_estimate_cost_usd(model, tokens_in, tokens_out):
        raise StalePricingError(f"price for {model!r} expired")

    monkeypatch.setattr("app.cost.service.estimate_cost_usd", fake_estimate_cost_usd)

    completed = await record_actual(db_session, reservation.spend.id, tokens_in=90_000, tokens_out=60_000)

    assert completed.status == "completed"
    assert completed.tokens_in == 90_000
    assert completed.tokens_out == 60_000
    assert completed.actual_cost_usd == reservation.spend.estimated_cost_usd


@pytest.mark.asyncio
async def test_record_actual_on_already_completed_row_raises(db_session):
    reservation = await reserve_spend(
        db_session, purpose="copilot", model="claude-haiku-4-5", estimated_tokens_in=1000, estimated_tokens_out=1000
    )
    await record_actual(db_session, reservation.spend.id, tokens_in=1000, tokens_out=1000)

    with pytest.raises(InvalidTransition):
        await record_actual(db_session, reservation.spend.id, tokens_in=1000, tokens_out=1000)


@pytest.mark.asyncio
async def test_release_reservation_frees_budget_for_a_new_reservation(db_session):
    reservation = await reserve_spend(
        db_session, purpose="war_room", model="claude-sonnet-5", estimated_tokens_in=2_000_000, estimated_tokens_out=266_667
    )
    released = await release_reservation(db_session, reservation.spend.id)
    assert released.status == "released"

    second = await reserve_spend(
        db_session, purpose="copilot", model="claude-sonnet-5", estimated_tokens_in=2_000_000, estimated_tokens_out=266_667
    )
    assert second.ok is True


@pytest.mark.asyncio
async def test_budget_status_is_zero_spent_by_default(db_session):
    status = await get_budget_status(db_session)

    assert status.spent_usd == Decimal("0")
    assert status.cap_usd == Decimal("10.00")
    assert status.remaining_usd == Decimal("10.00")
    assert status.exhausted is False


@pytest.mark.asyncio
async def test_budget_status_reflects_reserved_and_completed_spend(db_session):
    await reserve_spend(db_session, purpose="copilot", model="claude-haiku-4-5", estimated_tokens_in=1_000_000, estimated_tokens_out=1_000_000)

    status = await get_budget_status(db_session)

    assert status.spent_usd == Decimal("6.00")
    assert status.exhausted is False


@pytest.mark.asyncio
async def test_budget_status_respects_configured_org_cap(db_session):
    await update_org_config(
        db_session, changed_by_user_id=None, update=OrganizationConfigUpdate(anthropic_monthly_budget_usd_cap=5.00)
    )

    status = await get_budget_status(db_session)

    assert status.cap_usd == Decimal("5.00")
    assert status.remaining_usd == Decimal("5.00")


def _test_database_url() -> str:
    import re

    return re.sub(r"/([^/?]+)(\?.*)?$", r"/apextrade_test\2", get_settings().database_url)


@pytest.mark.asyncio
async def test_concurrent_reservations_never_jointly_exceed_the_cap(_schema):
    # Depends on _schema directly (not db_session) — this test needs the
    # tables to exist but deliberately does NOT want db_session's shared,
    # rolled-back transaction, since it needs two genuinely independent,
    # really-committing sessions to exercise real concurrency.
    # Regression (security review, CRITICAL): reserve_spend's cap check was
    # a read-then-insert race — two concurrent calls could each read a
    # stale "under cap" total and both commit, jointly exceeding the hard
    # $10 cap. This test uses two genuinely independent sessions/
    # transactions (not the shared, rolled-back db_session fixture) against
    # the real test database, so it actually exercises the
    # pg_advisory_xact_lock serialization rather than just re-asserting the
    # sequential-call behavior the other tests already cover.
    engine = create_async_engine(_test_database_url())
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)

    async def attempt():
        async with sessionmaker() as session:
            # $9.00 each at claude-sonnet-5 rates; two of these together
            # ($18.00) exceed the default $10.00 cap, so at most one may win.
            return await reserve_spend(
                session,
                purpose="copilot",
                model="claude-sonnet-5",
                estimated_tokens_in=1_000_000,
                estimated_tokens_out=400_000,
            )

    try:
        results = await asyncio.gather(attempt(), attempt())
        succeeded = [r for r in results if r.ok]
        assert len(succeeded) == 1
    finally:
        async with sessionmaker() as session:
            await session.execute(text("DELETE FROM llm_spend"))
            await session.execute(text("DELETE FROM config_revisions"))
            await session.execute(text("DELETE FROM organization_config"))
            await session.commit()
        await engine.dispose()


@pytest.mark.asyncio
async def test_previous_month_spend_does_not_count_toward_current_month(db_session):
    last_month = datetime.now(UTC).replace(day=1) - timedelta(days=1)
    old_row = LlmSpend(
        purpose="copilot",
        model="claude-sonnet-5",
        status="completed",
        estimated_cost_usd=Decimal("9.00"),
        actual_cost_usd=Decimal("9.00"),
        tokens_in=1,
        tokens_out=1,
        cache_tokens=0,
        user_id=None,
        created_at=last_month,
        updated_at=last_month,
    )
    db_session.add(old_row)
    await db_session.commit()

    status = await get_budget_status(db_session)

    assert status.spent_usd == Decimal("0")
