"""Alembic migration chain integrity — not exercised by the rest of the
suite, since tests build schema via Base.metadata.create_all, never via a
real `alembic upgrade` (see conftest.py's docstring). A broken or forked
migration chain would otherwise only surface the next time someone actually
ran migrations against a real database."""
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

_BACKEND_DIR = Path(__file__).resolve().parent.parent


def _script_directory() -> ScriptDirectory:
    config = Config(str(_BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(_BACKEND_DIR / "migrations"))
    return ScriptDirectory.from_config(config)


def test_migration_chain_has_exactly_one_head():
    heads = _script_directory().get_heads()
    assert len(heads) == 1


def test_migration_head_is_the_ledger_tables_migration():
    assert _script_directory().get_current_head() == "a7f3d9c2e841"
