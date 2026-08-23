import pytest
from sqlalchemy import select

from app.auth.models import User
from app.auth.security import verify_password
from app.cli import bootstrap_user


@pytest.mark.asyncio
async def test_bootstrap_user_creates_user_with_hashed_password(db_session):
    await bootstrap_user(db_session, email="new-desk-member@example.com", password="a-long-enough-password")

    user = (
        await db_session.execute(select(User).where(User.email == "new-desk-member@example.com"))
    ).scalar_one()
    assert verify_password("a-long-enough-password", user.password_hash)


@pytest.mark.asyncio
async def test_bootstrap_user_rejects_short_password(db_session):
    with pytest.raises(ValueError):
        await bootstrap_user(db_session, email="new-desk-member@example.com", password="short1")
