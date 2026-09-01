import uuid

import jwt
from fastapi import Depends, HTTPException, Request, WebSocket, WebSocketException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.auth.models import User
from app.auth.tokens import decode_access_token
from app.db.base import get_session, get_sessionmaker


def _parse_user_id_claim(claims: dict) -> uuid.UUID:
    """A malformed 'sub' claim (missing, or not a UUID) must never surface as
    an unhandled 500 — treat it the same as any other invalid token."""
    try:
        return uuid.UUID(claims["sub"])
    except (KeyError, ValueError) as exc:
        raise ValueError("invalid 'sub' claim") from exc


async def get_current_user(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> User:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")

    token = auth_header.removeprefix("Bearer ")
    try:
        claims = decode_access_token(token)
        user_id = _parse_user_id_claim(claims)
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from exc

    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User no longer exists")
    return user


async def get_current_user_ws(
    websocket: WebSocket,
    sessionmaker: async_sessionmaker[AsyncSession] = Depends(get_sessionmaker),
) -> User:
    """WS equivalent of get_current_user. Browser WebSocket handshakes can't
    set an Authorization header, so the access token travels as a query
    parameter instead (APEXTR-INFRA-011).

    Uses get_sessionmaker rather than get_session: get_session's session
    stays open for the entire lifetime of whatever depends on it, and this
    check runs inside a long-lived WebSocket connection — resolving it here
    would pin one pooled DB connection per idle client for as long as the
    browser tab stays open. A short-lived session is opened and closed just
    for this lookup instead.
    """
    token = websocket.query_params.get("token")
    if not token:
        raise WebSocketException(code=status.WS_1008_POLICY_VIOLATION, reason="Not authenticated")

    try:
        claims = decode_access_token(token)
        user_id = _parse_user_id_claim(claims)
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise WebSocketException(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid or expired token") from exc

    async with sessionmaker() as session:
        user = await session.get(User, user_id)
    if user is None:
        raise WebSocketException(code=status.WS_1008_POLICY_VIOLATION, reason="User no longer exists")
    return user


async def require_csrf(request: Request) -> None:
    from app.auth.csrf import verify_csrf

    cookie_value = request.cookies.get("apex_csrf")
    header_value = request.headers.get("X-CSRF-Token")
    if not verify_csrf(cookie_value, header_value):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "CSRF token missing or invalid")
