from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.csrf import generate_csrf_token
from app.auth.dependencies import get_current_user, require_csrf
from app.auth.models import PasswordResetToken, RefreshToken, TotpCredential, User
from app.auth.schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    LoginResponse,
    MeResponse,
    ResetPasswordRequest,
    TotpSetupResponse,
    TotpVerifyRequest,
)
from app.auth.security import hash_password, verify_password
from app.auth.tokens import (
    PASSWORD_RESET_TOKEN_TTL,
    REFRESH_TOKEN_TTL,
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
    hash_reset_token,
)
from app.auth.totp import generate_totp_secret, provisioning_uri, verify_totp_code
from app.db.base import get_session
from app.notifications.resend import send_password_reset_email

router = APIRouter()

REFRESH_COOKIE = "apex_refresh"
CSRF_COOKIE = "apex_csrf"

# A fixed, non-secret decoy hash — verified against on an unknown-email login
# attempt so the response takes the same time as a real wrong-password
# attempt. Not a real credential; nothing is protected by this value.
_DUMMY_PASSWORD_HASH = hash_password("timing-attack-decoy-password-not-a-real-account")


def _set_session_cookies(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        REFRESH_COOKIE, refresh_token, httponly=True, secure=True, samesite="lax",
        max_age=int(REFRESH_TOKEN_TTL.total_seconds()),
    )
    response.set_cookie(
        CSRF_COOKIE, generate_csrf_token(), httponly=False, secure=True, samesite="lax",
        max_age=int(REFRESH_TOKEN_TTL.total_seconds()),
    )


async def _issue_refresh_token(session: AsyncSession, user_id) -> str:
    raw_token = generate_refresh_token()
    session.add(
        RefreshToken(
            user_id=user_id,
            token_hash=hash_refresh_token(raw_token),
            state="active",
            expires_at=datetime.now(UTC) + REFRESH_TOKEN_TTL,
        )
    )
    return raw_token


@router.post("/api/auth/login", response_model=LoginResponse)
async def login(body: LoginRequest, response: Response, session: AsyncSession = Depends(get_session)):
    user = (await session.execute(select(User).where(User.email == body.email))).scalar_one_or_none()
    # Always run password verification, even for an unknown email, against a
    # fixed dummy hash — an unknown-email early-return would make login
    # measurably faster than a wrong-password attempt (no argon2 verify),
    # letting an attacker enumerate valid emails by response timing (§23.3).
    password_is_valid = verify_password(body.password, user.password_hash if user else _DUMMY_PASSWORD_HASH)
    if user is None or not password_is_valid:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")

    raw_refresh = await _issue_refresh_token(session, user.id)
    await session.commit()

    _set_session_cookies(response, raw_refresh)
    return LoginResponse(access_token=create_access_token(str(user.id)))


@router.post("/api/auth/refresh", response_model=LoginResponse, dependencies=[Depends(require_csrf)])
async def refresh(
    response: Response,
    session: AsyncSession = Depends(get_session),
    apex_refresh: str | None = Cookie(default=None),
):
    if apex_refresh is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "No refresh token")

    token_hash = hash_refresh_token(apex_refresh)
    current = (
        await session.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    ).scalar_one_or_none()

    if current is None or current.state != "active" or current.expires_at < datetime.now(UTC):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Refresh token invalid or expired")

    current.state = "rotated"
    raw_refresh = await _issue_refresh_token(session, current.user_id)
    await session.commit()

    _set_session_cookies(response, raw_refresh)
    return LoginResponse(access_token=create_access_token(str(current.user_id)))


@router.post("/api/auth/logout", dependencies=[Depends(require_csrf)])
async def logout(
    response: Response,
    session: AsyncSession = Depends(get_session),
    apex_refresh: str | None = Cookie(default=None),
):
    if apex_refresh is not None:
        token_hash = hash_refresh_token(apex_refresh)
        active_tokens = (
            await session.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
        ).scalars().all()
        for token in active_tokens:
            token.state = "revoked"
            token.revoked_at = datetime.now(UTC)
        await session.commit()

    response.delete_cookie(REFRESH_COOKIE)
    response.delete_cookie(CSRF_COOKIE)
    return {"status": "ok"}


@router.post("/api/auth/forgot-password")
async def forgot_password(body: ForgotPasswordRequest, session: AsyncSession = Depends(get_session)):
    user = (await session.execute(select(User).where(User.email == body.email))).scalar_one_or_none()
    if user is not None:
        raw_token = generate_refresh_token()
        session.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_reset_token(raw_token),
                state="issued",
                expires_at=datetime.now(UTC) + PASSWORD_RESET_TOKEN_TTL,
            )
        )
        await session.commit()
        await send_password_reset_email(to=user.email, reset_url=f"/reset-password?token={raw_token}")

    # §23.3: same 200 whether or not the email exists.
    return {"status": "ok"}


@router.post("/api/auth/reset-password")
async def reset_password(body: ResetPasswordRequest, session: AsyncSession = Depends(get_session)):
    token_hash = hash_reset_token(body.token)
    # FOR UPDATE: two concurrent requests with the same token must not both
    # observe state="issued" and both succeed (security review finding) —
    # the second request blocks here until the first commits its "used"
    # state, then re-reads it and is correctly rejected.
    reset_token = (
        await session.execute(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash).with_for_update()
        )
    ).scalar_one_or_none()

    if reset_token is None or reset_token.state != "issued" or reset_token.expires_at < datetime.now(UTC):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired reset token")

    user = await session.get(User, reset_token.user_id)
    user.password_hash = hash_password(body.new_password)
    reset_token.state = "used"
    reset_token.used_at = datetime.now(UTC)
    await session.commit()

    return {"status": "ok"}


@router.get("/api/me", response_model=MeResponse)
async def me(user: User = Depends(get_current_user)):
    return MeResponse(id=str(user.id), email=user.email)


@router.post("/api/auth/totp/setup", response_model=TotpSetupResponse)
async def totp_setup(user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    existing = (
        await session.execute(select(TotpCredential).where(TotpCredential.user_id == user.id))
    ).scalar_one_or_none()
    secret = generate_totp_secret()
    if existing is None:
        session.add(TotpCredential(user_id=user.id, secret=secret))
    else:
        existing.secret = secret
        existing.confirmed_at = None
    await session.commit()

    return TotpSetupResponse(secret=secret, provisioning_uri=provisioning_uri(secret, user.email))


@router.post("/api/auth/totp/verify")
async def totp_verify(
    body: TotpVerifyRequest, user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session)
):
    credential = (
        await session.execute(select(TotpCredential).where(TotpCredential.user_id == user.id))
    ).scalar_one_or_none()
    if credential is None or not verify_totp_code(credential.secret, body.code):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid TOTP code")

    credential.confirmed_at = datetime.now(UTC)
    await session.commit()
    return {"status": "ok"}
