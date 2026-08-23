"""CLI user bootstrap. No public /signup endpoint exists (PRD D9/NG8) — this
is the only way to create ApexTrade desk-member accounts."""

import argparse
import asyncio
import getpass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.auth.security import MIN_PASSWORD_LENGTH, hash_password
from app.db.base import create_engine_and_sessionmaker


async def bootstrap_user(session: AsyncSession, email: str, password: str) -> User:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")

    existing = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if existing is not None:
        raise ValueError(f"A user with email {email} already exists")

    user = User(email=email, password_hash=hash_password(password), created_at=datetime.now(UTC))
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


async def _main() -> None:
    parser = argparse.ArgumentParser(description="Create an ApexTrade desk-member account")
    parser.add_argument("--email", required=True)
    args = parser.parse_args()

    password = getpass.getpass("Password (12+ characters): ")
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm:
        raise SystemExit("Passwords did not match")

    _, sessionmaker = create_engine_and_sessionmaker()
    async with sessionmaker() as session:
        user = await bootstrap_user(session, email=args.email, password=password)

    print(f"Created user {user.email} ({user.id})")


if __name__ == "__main__":
    asyncio.run(_main())
