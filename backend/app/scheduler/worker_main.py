"""Worker container entrypoint — Phase 1 M4/M7. Spec: APEXTR-INFRA-014/023.

Runs `python -m app.scheduler.worker_main`. A bare asyncio loop, not a
scheduling library: none is installed and adding one is out of scope for
this milestone.

Two independent loops run concurrently via asyncio.gather: the existing
material-move monitor (slow cadence, 1-15 min, PRD §15.1) and the pipeline
driver added in APEXTR-INFRA-023 (fast fixed cadence) that claims and
executes QUEUED runs. They're deliberately on separate cadences — an
on-demand "Run Committee" request shouldn't wait for the next multi-minute
monitor cycle just because both jobs happen to live in one worker process.
"""
import asyncio
import logging

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.base import create_engine_and_sessionmaker

# Side-effect imports: this is the real worker process entrypoint, and
# ForeignKey("users.id")/("...") references elsewhere in the model graph
# (e.g. pipeline_runs.user_id, config_revisions.changed_by_user_id) are bare
# strings that only resolve once the referenced model class has actually
# been imported into this process. Mirrors the identical block in
# backend/tests/conftest.py, which needed this for the same reason.
from app.auth import models as auth_models  # noqa: F401
from app.config_ import models as config_models  # noqa: F401
from app.pipeline import models as pipeline_models  # noqa: F401
from app.watchlist import models as watchlist_models  # noqa: F401

from app.config_.service import get_or_create_org_config
from app.pipeline.driver import claim_next_queued_run, run_pipeline_stages
from app.scheduler.monitor import run_monitor_once

logger = logging.getLogger(__name__)

DEFAULT_INTERVAL_MINUTES = 5
# PRD §15.1: configurable 1-15 minutes. Mirrors the bound already enforced on
# the config write path (app/config_/schemas.py's scheduler_lightweight_monitor_interval_minutes,
# ge=1/le=15) — enforced again here so a malformed value read from the
# database (manual edit, migration gap) can never produce a zero/negative
# sleep (a hot loop) or a non-numeric value (a crash).
MIN_INTERVAL_MINUTES = 1
MAX_INTERVAL_MINUTES = 15

# Independent of the monitor's minutes-scale cadence above — this is how
# often the driver checks for QUEUED runs once it has drained everything
# currently queued. Short enough that an on-demand run starts promptly,
# long enough not to hot-loop the DB when idle.
DRIVER_POLL_INTERVAL_SECONDS = 5

# Security review (MEDIUM-02): an upper bound on how many QUEUED runs one
# drain cycle will drive before yielding back to the sleep/monitor loop.
# There is no rate limit yet on the create-run REST endpoint (PRD §15.7,
# tracked as a separate follow-up spec), so this is the only thing standing
# between a burst of queued runs and the worker process being monopolized.
MAX_RUNS_PER_DRIVER_CYCLE = 20


def _resolve_interval_minutes(raw_value: object) -> int:
    try:
        minutes = int(raw_value)
    except (TypeError, ValueError):
        return DEFAULT_INTERVAL_MINUTES
    return max(MIN_INTERVAL_MINUTES, min(MAX_INTERVAL_MINUTES, minutes))


async def _run_one_cycle(sessionmaker: async_sessionmaker[AsyncSession]) -> int:
    async with sessionmaker() as session:
        org_config = await get_or_create_org_config(session)
        interval_minutes = _resolve_interval_minutes(
            org_config.scheduler_policy.get("lightweight_monitor_interval_minutes")
        )
        result = await run_monitor_once(session)
        logger.info(
            "monitor cycle: checked=%d triggered=%s skipped_already_running=%s",
            len(result.checked), result.triggered, result.skipped_already_running,
        )
    return interval_minutes


async def _monitor_loop(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    while True:
        try:
            interval_minutes = await _run_one_cycle(sessionmaker)
            await asyncio.sleep(interval_minutes * 60)
        except Exception:
            # One bad cycle (e.g. a transient DB blip, or a malformed
            # config value the resolver above couldn't fully protect
            # against) must not crash the worker process — log and retry
            # on the default cadence. The sleep lives inside this same
            # try so a crash during sleep itself (shouldn't happen, but
            # cheap to cover) is caught too.
            logger.exception("monitor cycle failed, will retry")
            await asyncio.sleep(DEFAULT_INTERVAL_MINUTES * 60)


async def _drive_one_queued_run(sessionmaker: async_sessionmaker[AsyncSession]) -> bool:
    """Claims and fully drives at most one QUEUED run. Returns False when
    there was nothing queued, so the caller knows to stop draining and
    sleep rather than spin."""
    async with sessionmaker() as session:
        run = await claim_next_queued_run(session)
        if run is None:
            return False
        await run_pipeline_stages(session, run.id, run.symbol, run.user_id)
        return True


async def _drain_queued_runs(sessionmaker: async_sessionmaker[AsyncSession], max_runs: int = MAX_RUNS_PER_DRIVER_CYCLE) -> int:
    """Drives up to max_runs QUEUED runs, stopping early if none remain.

    Security review (MEDIUM-02): with no rate limit yet on the create-run
    REST endpoint (PRD §15.7 — tracked separately), an unbounded drain here
    would let a burst of queued runs monopolize the worker process
    indefinitely. Capping this per cycle bounds that regardless of when the
    rate-limit spec lands; the monitor loop still gets a turn every
    DRIVER_POLL_INTERVAL_SECONDS even under a flood.
    """
    drained = 0
    while drained < max_runs:
        if not await _drive_one_queued_run(sessionmaker):
            break
        drained += 1
    return drained


async def _driver_loop(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    while True:
        try:
            await _drain_queued_runs(sessionmaker)
        except Exception:
            # Same fault-isolation rationale as _monitor_loop: a bad run
            # must not crash the worker process — the failing PipelineRun
            # is left for a human/ops-tool to investigate, not silently
            # retried in a hot loop.
            logger.exception("pipeline driver cycle failed, will retry")
        await asyncio.sleep(DRIVER_POLL_INTERVAL_SECONDS)


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    engine, sessionmaker = create_engine_and_sessionmaker()
    try:
        await asyncio.gather(_monitor_loop(sessionmaker), _driver_loop(sessionmaker))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
