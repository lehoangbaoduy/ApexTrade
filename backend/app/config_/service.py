import uuid
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config_.models import (
    ORG_CONFIG_SINGLETON_ID,
    ConfigRevision,
    OrganizationConfig,
    UserPreferences,
)
from app.config_.schemas import (
    DEFAULT_BUDGET_POLICY,
    DEFAULT_RISK_POLICY,
    DEFAULT_SCHEDULER_POLICY,
    OrganizationConfigUpdate,
    UserPreferencesUpdate,
)

RISK_POLICY_FIELDS = {
    "max_position_pct_nav",
    "max_loss_pct_nav_per_trade",
    "max_sector_pct_nav",
    "max_simultaneous_names",
    "daily_loss_halt_pct_nav",
    "var_ceiling_pct_nav",
    "dis_floor",
    "gross_delta_exposure_ceiling_pct_nav",
    "gamma_stress_ceiling_pct_nav",
}

SCHEDULER_POLICY_FIELD_MAP = {
    "scheduler_lightweight_monitor_interval_minutes": "lightweight_monitor_interval_minutes",
    "scheduler_full_committee_eligibility_interval_minutes": "full_committee_eligibility_interval_minutes",
}

BUDGET_POLICY_FIELD_MAP = {
    "anthropic_monthly_budget_usd_cap": "anthropic_monthly_budget_usd_cap",
}


async def get_or_create_org_config(session: AsyncSession) -> OrganizationConfig:
    config = await session.get(OrganizationConfig, ORG_CONFIG_SINGLETON_ID)
    if config is not None:
        return config

    config = OrganizationConfig(
        id=ORG_CONFIG_SINGLETON_ID,
        risk_policy=dict(DEFAULT_RISK_POLICY),
        scheduler_policy=dict(DEFAULT_SCHEDULER_POLICY),
        budget_policy=dict(DEFAULT_BUDGET_POLICY),
        paper_trading_only=True,
        risk_approval_required=True,
        revision=1,
    )
    session.add(config)
    session.add(ConfigRevision(revision=1, changed_by_user_id=None, created_at=datetime.now(UTC)))
    try:
        await session.commit()
    except IntegrityError:
        # Concurrent first-request race: another request's insert of the same
        # singleton row won between our read and our commit. Its row is the
        # real one now — re-fetch rather than erroring.
        await session.rollback()
        return await session.get(OrganizationConfig, ORG_CONFIG_SINGLETON_ID)
    await session.refresh(config)
    return config


async def update_org_config(
    session: AsyncSession, changed_by_user_id: uuid.UUID, update: OrganizationConfigUpdate
) -> OrganizationConfig:
    config = await get_or_create_org_config(session)
    fields = update.model_dump(exclude_none=True)

    risk_policy = dict(config.risk_policy)
    for field_name in RISK_POLICY_FIELDS:
        if field_name in fields:
            risk_policy[field_name] = fields[field_name]
    config.risk_policy = risk_policy

    scheduler_policy = dict(config.scheduler_policy)
    for field_name, policy_key in SCHEDULER_POLICY_FIELD_MAP.items():
        if field_name in fields:
            scheduler_policy[policy_key] = fields[field_name]
    config.scheduler_policy = scheduler_policy

    budget_policy = dict(config.budget_policy)
    for field_name, policy_key in BUDGET_POLICY_FIELD_MAP.items():
        if field_name in fields:
            budget_policy[policy_key] = fields[field_name]
    config.budget_policy = budget_policy

    # Server-side lock, independent of the update schema already excluding
    # these fields (PRD §26.12: locked guarantees, not toggles).
    config.paper_trading_only = True
    config.risk_approval_required = True

    config.revision += 1
    session.add(ConfigRevision(revision=config.revision, changed_by_user_id=changed_by_user_id, created_at=datetime.now(UTC)))
    await session.commit()
    await session.refresh(config)
    return config


async def get_or_create_user_preferences(session: AsyncSession, user_id: uuid.UUID) -> UserPreferences:
    prefs = await session.get(UserPreferences, user_id)
    if prefs is not None:
        return prefs

    prefs = UserPreferences(user_id=user_id, focus_symbol=None, theme="dark")
    session.add(prefs)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        return await session.get(UserPreferences, user_id)
    await session.refresh(prefs)
    return prefs


async def update_user_preferences(
    session: AsyncSession, user_id: uuid.UUID, update: UserPreferencesUpdate
) -> UserPreferences:
    prefs = await get_or_create_user_preferences(session, user_id)
    fields = update.model_dump(exclude_none=True)

    if "focus_symbol" in fields:
        prefs.focus_symbol = fields["focus_symbol"]
    if "theme" in fields:
        prefs.theme = fields["theme"]

    await session.commit()
    await session.refresh(prefs)
    return prefs
