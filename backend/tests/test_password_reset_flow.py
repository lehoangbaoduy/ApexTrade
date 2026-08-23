import pytest
from sqlalchemy import select

from app.auth.models import PasswordResetToken, User
from app.auth.security import hash_password, verify_password


async def _make_user(db_session, email="trader@example.com"):
    from datetime import UTC, datetime

    user = User(email=email, password_hash=hash_password("original-password-12"), created_at=datetime.now(UTC))
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.mark.asyncio
async def test_forgot_password_always_returns_200_regardless_of_email_existing(client, db_session):
    """§23.3: do not reveal whether an arbitrary email exists."""
    await _make_user(db_session)
    response_known = await client.post("/api/auth/forgot-password", json={"email": "trader@example.com"})
    response_unknown = await client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})

    assert response_known.status_code == 200
    assert response_unknown.status_code == 200


@pytest.mark.asyncio
async def test_forgot_password_creates_a_reset_token_for_known_user(client, db_session):
    user = await _make_user(db_session)

    await client.post("/api/auth/forgot-password", json={"email": user.email})

    tokens = (
        await db_session.execute(select(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
    ).scalars().all()
    assert len(tokens) == 1
    assert tokens[0].state == "issued"


@pytest.mark.asyncio
async def test_reset_password_with_valid_token_changes_password(client, db_session):
    from app.auth.tokens import generate_refresh_token, hash_reset_token

    user = await _make_user(db_session)
    raw_token = generate_refresh_token()
    from datetime import UTC, datetime, timedelta

    db_session.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_reset_token(raw_token),
            state="issued",
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        )
    )
    await db_session.commit()

    response = await client.post(
        "/api/auth/reset-password", json={"token": raw_token, "new_password": "brand-new-password-12"}
    )

    assert response.status_code == 200
    await db_session.refresh(user)
    assert verify_password("brand-new-password-12", user.password_hash)
