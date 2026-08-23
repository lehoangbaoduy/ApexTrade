import asyncpg
import pytest

from app.core.settings import get_settings


@pytest.mark.asyncio
async def test_dev_database_users_table_survives_the_test_suite(db_session):
    """Regression: the test suite must build/tear down its schema in a
    dedicated apextrade_test database, never in the real dev database that
    Alembic manages — otherwise running pytest silently drops real dev data
    (this happened once: `alembic upgrade head` created the tables, then the
    next `pytest` run's session-scoped drop_all wiped them again)."""
    dev_dsn = get_settings().database_url.replace("postgresql+asyncpg://", "postgresql://")
    conn = await asyncpg.connect(dev_dsn)
    try:
        exists = await conn.fetchval(
            "SELECT 1 FROM information_schema.tables WHERE table_schema='public' AND table_name='users'"
        )
    finally:
        await conn.close()

    assert exists == 1, "the dev database's users table must not be dropped by the test suite"
