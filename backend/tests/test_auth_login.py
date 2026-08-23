import pytest
from sqlalchemy import select

from app.auth.models import RefreshToken, User
from app.auth.security import hash_password


async def _make_user(db_session, email="trader@example.com", password="a-long-enough-password"):
    from datetime import UTC, datetime

    user = User(email=email, password_hash=hash_password(password), created_at=datetime.now(UTC))
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.mark.asyncio
async def test_login_with_correct_password_sets_cookies(client, db_session):
    await _make_user(db_session)

    response = await client.post("/api/auth/login", json={"email": "trader@example.com", "password": "a-long-enough-password"})

    assert response.status_code == 200
    assert "apex_refresh" in response.cookies
    assert "apex_csrf" in response.cookies
    assert "access_token" in response.json()


@pytest.mark.asyncio
async def test_login_with_wrong_password_is_rejected(client, db_session):
    await _make_user(db_session)

    response = await client.post("/api/auth/login", json={"email": "trader@example.com", "password": "totally-wrong-password"})

    assert response.status_code == 401
    assert "apex_refresh" not in response.cookies


@pytest.mark.asyncio
async def test_login_with_unknown_email_is_rejected(client, db_session):
    response = await client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "a-long-enough-password"})

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_login_always_runs_password_verification_even_for_unknown_email(client, db_session, monkeypatch):
    """Regression: an unknown-email login must take the same code path (and
    therefore roughly the same time) as a wrong-password login for a real
    account — otherwise an attacker can enumerate valid emails by response
    timing (§23.3, security review finding)."""
    calls = []
    import app.auth.router as router_module

    real_verify = router_module.verify_password

    def spy_verify(password, password_hash):
        calls.append(password_hash)
        return real_verify(password, password_hash)

    monkeypatch.setattr(router_module, "verify_password", spy_verify)

    await _make_user(db_session, email="known@example.com")

    await client.post("/api/auth/login", json={"email": "known@example.com", "password": "wrong-password-entirely"})
    await client.post("/api/auth/login", json={"email": "nobody-at-all@example.com", "password": "wrong-password-entirely"})

    assert len(calls) == 2
    assert calls[0] != calls[1]  # real user's hash vs. the fixed decoy hash


@pytest.mark.asyncio
async def test_refresh_rotates_token_and_marks_old_one_rotated(client, db_session):
    await _make_user(db_session)
    login = await client.post("/api/auth/login", json={"email": "trader@example.com", "password": "a-long-enough-password"})
    old_refresh_cookie = login.cookies["apex_refresh"]
    csrf_cookie = login.cookies["apex_csrf"]

    response = await client.post(
        "/api/auth/refresh",
        cookies={"apex_refresh": old_refresh_cookie, "apex_csrf": csrf_cookie},
        headers={"X-CSRF-Token": csrf_cookie},
    )

    assert response.status_code == 200
    assert response.cookies["apex_refresh"] != old_refresh_cookie

    rows = (await db_session.execute(select(RefreshToken))).scalars().all()
    assert any(r.state == "rotated" for r in rows)
    assert any(r.state == "active" for r in rows)


@pytest.mark.asyncio
async def test_refresh_without_csrf_header_is_rejected(client, db_session):
    await _make_user(db_session)
    login = await client.post("/api/auth/login", json={"email": "trader@example.com", "password": "a-long-enough-password"})

    response = await client.post(
        "/api/auth/refresh",
        cookies={"apex_refresh": login.cookies["apex_refresh"], "apex_csrf": login.cookies["apex_csrf"]},
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_logout_revokes_refresh_token(client, db_session):
    await _make_user(db_session)
    login = await client.post("/api/auth/login", json={"email": "trader@example.com", "password": "a-long-enough-password"})
    csrf_cookie = login.cookies["apex_csrf"]

    response = await client.post(
        "/api/auth/logout",
        cookies={"apex_refresh": login.cookies["apex_refresh"], "apex_csrf": csrf_cookie},
        headers={"X-CSRF-Token": csrf_cookie},
    )

    assert response.status_code == 200
    rows = (await db_session.execute(select(RefreshToken))).scalars().all()
    assert all(r.state == "revoked" for r in rows)
