import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.settings import get_settings
from app.db.base import Base

# Import every model module so its tables register on Base.metadata before
# autogenerate compares it against the live database.
from app.auth import models as _auth_models  # noqa: F401,E402
from app.config_ import models as _config_models  # noqa: F401,E402
from app.market import models as _market_models  # noqa: F401,E402
from app.cost import models as _cost_models  # noqa: F401,E402
from app.pipeline import models as _pipeline_models  # noqa: F401,E402
from app.risk import models as _risk_models  # noqa: F401,E402
from app.watchlist import models as _watchlist_models  # noqa: F401,E402

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=get_settings().database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    engine = create_async_engine(get_settings().database_url)
    async with engine.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
