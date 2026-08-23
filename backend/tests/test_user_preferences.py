from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.auth.models import User
from app.auth.security import hash_password
from app.config_.schemas import UserPreferencesUpdate
from app.config_.service import get_or_create_user_preferences, update_user_preferences


async def _make_user(db_session, email="prefs@example.com"):
    user = User(email=email, password_hash=hash_password("a-long-enough-password"), created_at=datetime.now(UTC))
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.mark.asyncio
async def test_get_or_create_user_preferences_has_sensible_defaults(db_session):
    user = await _make_user(db_session)

    prefs = await get_or_create_user_preferences(db_session, user_id=user.id)

    assert prefs.focus_symbol is None
    assert prefs.theme == "dark"


@pytest.mark.asyncio
async def test_update_user_preferences_sets_focus_symbol(db_session):
    user = await _make_user(db_session)
    await get_or_create_user_preferences(db_session, user_id=user.id)

    updated = await update_user_preferences(db_session, user_id=user.id, update=UserPreferencesUpdate(focus_symbol="NVDA"))

    assert updated.focus_symbol == "NVDA"


def test_user_preferences_update_rejects_overlong_theme():
    """Regression: the `theme` column is String(20); without a matching
    Pydantic max_length, an overlong value passes validation and fails as an
    unhandled 500 at commit time instead of a clean 422 (security review
    finding)."""
    with pytest.raises(ValidationError):
        UserPreferencesUpdate(theme="a" * 21)


@pytest.mark.asyncio
async def test_two_users_have_independent_focus_symbols(db_session):
    user_a = await _make_user(db_session, email="a@example.com")
    user_b = await _make_user(db_session, email="b@example.com")
    await get_or_create_user_preferences(db_session, user_id=user_a.id)
    await get_or_create_user_preferences(db_session, user_id=user_b.id)

    await update_user_preferences(db_session, user_id=user_a.id, update=UserPreferencesUpdate(focus_symbol="NVDA"))
    await update_user_preferences(db_session, user_id=user_b.id, update=UserPreferencesUpdate(focus_symbol="MSFT"))

    prefs_a = await get_or_create_user_preferences(db_session, user_id=user_a.id)
    prefs_b = await get_or_create_user_preferences(db_session, user_id=user_b.id)

    assert prefs_a.focus_symbol == "NVDA"
    assert prefs_b.focus_symbol == "MSFT"
