import re
from collections.abc import AsyncIterator

import asyncpg
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.settings import get_settings
from app.db.base import Base

# Import every model module so its tables register on Base.metadata before
# create_all runs below.
from app.auth import models as auth_models  # noqa: F401
from app.config_ import models as config_models  # noqa: F401
from app.ledger import models as ledger_models  # noqa: F401
from app.pipeline import models as pipeline_models  # noqa: F401
from app.risk import models as risk_models  # noqa: F401
from app.watchlist import models as watchlist_models  # noqa: F401


def _test_database_url() -> str:
    """A dedicated apextrade_test database, derived from the configured dev
    DATABASE_URL — tests must never create/drop tables against the real dev
    database Alembic manages (that destroyed real dev data once already)."""
    url = get_settings().database_url
    return re.sub(r"/([^/?]+)(\?.*)?$", r"/apextrade_test\2", url)


async def _ensure_test_database_exists() -> None:
    admin_dsn = _test_database_url().replace("postgresql+asyncpg://", "postgresql://").rsplit("/", 1)[0] + "/postgres"
    conn = await asyncpg.connect(admin_dsn)
    try:
        exists = await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = 'apextrade_test'")
        if not exists:
            await conn.execute("CREATE DATABASE apextrade_test")
    finally:
        await conn.close()


@pytest_asyncio.fixture(scope="session")
async def _schema():
    await _ensure_test_database_exists()
    engine = create_async_engine(_test_database_url())
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(_schema) -> AsyncIterator[AsyncSession]:
    """One real Postgres connection per test, wrapped in a transaction that is
    always rolled back — real DB behavior, no cross-test leakage."""
    # join_transaction_mode="create_savepoint": without this, a Session bound
    # directly to an already-begun Connection can't give service-layer
    # session.commit() calls real per-commit semantics — SQLAlchemy has
    # nothing to commit *to* but the fixture's own outer transaction, so nested
    # commits are inert and a later session.rollback() unwinds the entire test,
    # not just the failing operation (confirmed empirically: an independent
    # connection never saw a "committed" row mid-test, and a mid-test rollback
    # wiped work from an earlier, already-"committed" step). This mode wraps
    # each logical transaction in a real SAVEPOINT instead, so commit/rollback
    # behave the same way they do against production's plain engine-bound
    # session in app.db.base.get_session.
    engine = create_async_engine(_test_database_url())
    connection = await engine.connect()
    transaction = await connection.begin()
    sessionmaker = async_sessionmaker(
        bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
    )
    session = sessionmaker()
    try:
        yield session
    finally:
        await session.close()
        await transaction.rollback()
        await connection.close()
        await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session) -> AsyncIterator[AsyncClient]:
    from app.db.base import get_session
    from app.main import create_app

    app = create_app()
    app.dependency_overrides[get_session] = lambda: db_session

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
