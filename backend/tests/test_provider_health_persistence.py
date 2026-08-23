import pytest
from sqlalchemy import select

from app.market.models import ProviderHealth
from app.market.service import get_all_provider_health, record_probe_result


@pytest.mark.asyncio
async def test_first_probe_ever_creates_a_row_starting_unavailable(db_session):
    # Cold start must never fabricate a healthy state before any real probe
    # has actually succeeded three times in a row (D59).
    row = await record_probe_result(db_session, provider_name="fred", success=True)

    assert row.status == "UNAVAILABLE"
    assert row.consecutive_successes == 1
    assert row.last_error is None


@pytest.mark.asyncio
async def test_three_consecutive_successful_probes_reach_healthy(db_session):
    await record_probe_result(db_session, provider_name="fred", success=True)
    await record_probe_result(db_session, provider_name="fred", success=True)
    row = await record_probe_result(db_session, provider_name="fred", success=True)

    assert row.status == "HEALTHY"
    assert row.consecutive_successes == 0


@pytest.mark.asyncio
async def test_first_ever_failed_probe_records_the_error_and_stays_unavailable(db_session):
    # A never-probed provider already starts at the worst state (UNAVAILABLE)
    # — a failure can't demote it further, it just records the error.
    row = await record_probe_result(db_session, provider_name="fred", success=False, error="connection timeout")

    assert row.status == "UNAVAILABLE"
    assert row.last_error == "connection timeout"


@pytest.mark.asyncio
async def test_failed_probe_demotes_a_healthy_provider_to_degraded(db_session):
    await record_probe_result(db_session, provider_name="fred", success=True)
    await record_probe_result(db_session, provider_name="fred", success=True)
    await record_probe_result(db_session, provider_name="fred", success=True)

    row = await record_probe_result(db_session, provider_name="fred", success=False, error="connection timeout")

    assert row.status == "DEGRADED"
    assert row.last_error == "connection timeout"


@pytest.mark.asyncio
async def test_overlong_error_message_is_truncated_before_storage(db_session):
    # Regression (code review): last_error is a bounded DB column; an
    # unbounded exception message must be truncated here, not allowed to
    # raise a DataError out of record_probe_result on insert.
    huge_error = "x" * 5000

    row = await record_probe_result(db_session, provider_name="fred", success=False, error=huge_error)

    assert row.last_error is not None
    assert len(row.last_error) <= 1000


@pytest.mark.asyncio
async def test_successful_probe_clears_previous_error(db_session):
    await record_probe_result(db_session, provider_name="fred", success=False, error="connection timeout")
    row = await record_probe_result(db_session, provider_name="fred", success=True)

    assert row.last_error is None


@pytest.mark.asyncio
async def test_probe_result_persists_across_calls_same_provider_row(db_session):
    await record_probe_result(db_session, provider_name="alpaca_market_data", success=False)
    await record_probe_result(db_session, provider_name="alpaca_market_data", success=False)

    rows = (await db_session.execute(
        select(ProviderHealth).where(ProviderHealth.provider_name == "alpaca_market_data")
    )).scalars().all()
    assert len(rows) == 1
    assert rows[0].status == "UNAVAILABLE"


@pytest.mark.asyncio
async def test_get_all_provider_health_returns_rows_by_name(db_session):
    await record_probe_result(db_session, provider_name="fred", success=True)
    await record_probe_result(db_session, provider_name="sec_edgar", success=False, error="no user agent")

    rows = await get_all_provider_health(db_session)
    names = {row.provider_name for row in rows}

    assert {"fred", "sec_edgar"} <= names
