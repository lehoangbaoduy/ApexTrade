import pytest

from app.config_.schemas import OrganizationConfigUpdate
from app.config_.service import get_or_create_org_config, update_org_config


@pytest.mark.asyncio
async def test_get_or_create_org_config_returns_prd_defaults_on_first_access(db_session):
    config = await get_or_create_org_config(db_session)

    assert config.paper_trading_only is True
    assert config.risk_approval_required is True
    assert config.risk_policy["max_position_pct_nav"] == pytest.approx(0.10)
    assert config.risk_policy["daily_loss_halt_pct_nav"] == pytest.approx(0.02)
    assert config.scheduler_policy["lightweight_monitor_interval_minutes"] == 5
    assert config.scheduler_policy["full_committee_eligibility_interval_minutes"] == 30
    assert config.budget_policy["anthropic_monthly_budget_usd_cap"] == pytest.approx(10.00)
    assert config.revision == 1


@pytest.mark.asyncio
async def test_get_or_create_org_config_is_idempotent(db_session):
    first = await get_or_create_org_config(db_session)
    second = await get_or_create_org_config(db_session)

    assert first.id == second.id
    assert second.revision == 1


@pytest.mark.asyncio
async def test_update_org_config_increments_revision(db_session):
    from app.auth.models import User
    from app.auth.security import hash_password
    from datetime import UTC, datetime

    user = User(email="config-editor@example.com", password_hash=hash_password("a-long-enough-password"), created_at=datetime.now(UTC))
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    await get_or_create_org_config(db_session)

    updated = await update_org_config(
        db_session,
        changed_by_user_id=user.id,
        update=OrganizationConfigUpdate(scheduler_lightweight_monitor_interval_minutes=10),
    )

    assert updated.revision == 2
    assert updated.scheduler_policy["lightweight_monitor_interval_minutes"] == 10


@pytest.mark.asyncio
async def test_update_org_config_rejects_scheduler_interval_out_of_bounds(db_session):
    from app.auth.models import User
    from app.auth.security import hash_password
    from datetime import UTC, datetime

    user = User(email="config-editor2@example.com", password_hash=hash_password("a-long-enough-password"), created_at=datetime.now(UTC))
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    with pytest.raises(ValueError):
        OrganizationConfigUpdate(scheduler_lightweight_monitor_interval_minutes=16)  # bound is 1-15

    with pytest.raises(ValueError):
        OrganizationConfigUpdate(scheduler_full_committee_eligibility_interval_minutes=200)  # bound is 15-120


@pytest.mark.asyncio
async def test_update_org_config_rejects_budget_cap_above_ten_dollars(db_session):
    with pytest.raises(ValueError):
        OrganizationConfigUpdate(anthropic_monthly_budget_usd_cap=25.00)
