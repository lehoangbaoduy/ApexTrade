from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from starlette.requests import HTTPConnection

from app.core.settings import get_settings


class Base(DeclarativeBase):
    pass


def create_engine_and_sessionmaker() -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    """Build a fresh engine bound to the caller's current event loop.

    Deliberately not process-wide/lru_cache'd: an asyncpg connection pool is
    bound to the event loop that created it, so a cached singleton breaks the
    moment a second event loop touches it (a fresh test run, a second app
    instance). Call this once per app lifespan (see app.main.create_app) and
    store the results on app.state instead.
    """
    engine = create_async_engine(get_settings().database_url, pool_pre_ping=True)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    return engine, sessionmaker


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.sessionmaker() as session:
        yield session


async def get_sessionmaker(conn: HTTPConnection) -> async_sessionmaker[AsyncSession]:
    """A session *factory*, not a session — for callers (e.g. a long-lived
    WebSocket) that must not hold one request-scoped session open for the
    whole connection lifetime the way get_session's yield does. HTTPConnection
    (not Request) so this resolves for both HTTP and WebSocket routes."""
    return conn.app.state.sessionmaker
