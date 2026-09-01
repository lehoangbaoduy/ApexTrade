"""Regression test for APEXTR-INFRA-027.

backend/app/scheduler/worker_main.py is the real worker process entrypoint
(python -m app.scheduler.worker_main). Its import graph never touched
app.auth.models, so SQLAlchemy's declarative Base.metadata never registered
the `users` table in that process -- pipeline_runs.user_id's
ForeignKey("users.id") is a bare string reference that only resolves once
something in-process actually imports the User class. The result: every
real queued PipelineRun crash-looped forever in claim_next_queued_run's
session.commit() with sqlalchemy.exc.NoReferencedTableError.

This can't be caught by an ordinary in-process pytest test: conftest.py
itself imports every model module (see its own noqa: F401 block) before any
test runs, so by the time a test imports app.scheduler.worker_main, Base's
registry is already complete regardless of what worker_main.py imports --
sys.modules caching makes the bug invisible from inside the same process
that already ran conftest.py. Reproducing it requires a fresh subprocess
that imports *only* what worker_main.py itself imports, with no conftest.py
in play.
"""
import subprocess
import sys
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parent.parent


def test_worker_main_import_graph_registers_users_table_for_pipeline_run_fk():
    """A fresh process that imports app.scheduler.worker_main must be able to
    resolve pipeline_runs.user_id -> users.id without importing anything else.

    Base.metadata.sorted_tables is exactly what SQLAlchemy's flush-time FK
    resolution calls internally (sqlalchemy/sql/ddl.py sort_tables ->
    sort_tables_and_constraints) -- the same call path that crashed in
    claim_next_queued_run's real session.commit().
    """
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import app.scheduler.worker_main\n"
            "from app.db.base import Base\n"
            "Base.metadata.sorted_tables\n"
            "print('OK')\n",
        ],
        capture_output=True,
        text=True,
        cwd=str(_BACKEND_DIR),
        timeout=30,
    )

    assert result.returncode == 0, (
        f"stdout={result.stdout!r} stderr={result.stderr!r}"
    )
    assert "OK" in result.stdout
