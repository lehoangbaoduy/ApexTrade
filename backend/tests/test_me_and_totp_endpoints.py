import pyotp
import pytest

from app.auth.models import User
from app.auth.security import hash_password


async def _make_user_and_login(client, db_session, email="trader@example.com"):
    from datetime import UTC, datetime

    user = User(email=email, password_hash=hash_password("a-long-enough-password"), created_at=datetime.now(UTC))
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    login = await client.post("/api/auth/login", json={"email": email, "password": "a-long-enough-password"})
    access_token = login.json()["access_token"]
    return user, access_token


@pytest.mark.asyncio
async def test_me_requires_valid_access_token(client, db_session):
    response = await client.get("/api/me")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_me_returns_current_user_email(client, db_session):
    user, access_token = await _make_user_and_login(client, db_session)

    response = await client.get("/api/me", headers={"Authorization": f"Bearer {access_token}"})

    assert response.status_code == 200
    assert response.json()["email"] == user.email


@pytest.mark.asyncio
async def test_totp_setup_then_verify_round_trip(client, db_session):
    _, access_token = await _make_user_and_login(client, db_session)
    headers = {"Authorization": f"Bearer {access_token}"}

    setup = await client.post("/api/auth/totp/setup", headers=headers)
    assert setup.status_code == 200
    secret = setup.json()["secret"]

    code = pyotp.TOTP(secret).now()
    verify = await client.post("/api/auth/totp/verify", json={"code": code}, headers=headers)

    assert verify.status_code == 200


@pytest.mark.asyncio
async def test_totp_verify_rejects_wrong_code(client, db_session):
    _, access_token = await _make_user_and_login(client, db_session)
    headers = {"Authorization": f"Bearer {access_token}"}

    await client.post("/api/auth/totp/setup", headers=headers)
    verify = await client.post("/api/auth/totp/verify", json={"code": "000000"}, headers=headers)

    assert verify.status_code == 400
