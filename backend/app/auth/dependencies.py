import uuid

import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.auth.tokens import decode_access_token
from app.db.base import get_session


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
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from exc

    user = await session.get(User, uuid.UUID(claims["sub"]))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User no longer exists")
    return user


async def require_csrf(request: Request) -> None:
    from app.auth.csrf import verify_csrf

    cookie_value = request.cookies.get("apex_csrf")
    header_value = request.headers.get("X-CSRF-Token")
    if not verify_csrf(cookie_value, header_value):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "CSRF token missing or invalid")
