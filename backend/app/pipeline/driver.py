"""Pipeline run driver — orchestration layer. Spec: APEXTR-INFRA-023.

Neither the REST endpoint nor the M4 scheduler ever called
run_analysis_stage/run_cio_stage — both created only orphaned QUEUED runs.
This module is what finally drives a run to completion: claim_next_queued_run
atomically picks up work (race-safe under concurrent workers via
SELECT ... FOR UPDATE SKIP LOCKED), and run_pipeline_stages sequences the two
stages that exist this phase.

A concurrent cancel_run (a different session, a different transaction) can
land at any point while a stage is in flight — cancel_run has already
transitioned the affected PipelineStage rows to SKIPPED and the run itself
to CANCELED by the time it commits. run_pipeline_stages must never clobber
that outcome with a later FAILED/COMPLETED write of its own.

Security review (APEXTR-INFRA-023, CRITICAL-01): an earlier version of this
module re-checked status via `session.get(PipelineRun, run_id)`. Because the
sessionmaker is configured with expire_on_commit=False, a row loaded earlier
in the SAME session — e.g. the one claim_next_queued_run just returned and
the caller is still holding a reference to (as every real caller does,
mirroring worker_main._drive_one_queued_run's `run` local) — sits in the
identity map as a live object that `.get()` returns without hitting the
database at all. A concurrent cancel_run committed by a *different* session
is therefore invisible to it: `_current_status` would keep reporting the
stale in-memory "RUNNING" indefinitely, and a naive read-then-write
`_finalize_run` would then silently overwrite the real CANCELED row with
NO_TRADE/COMPLETED/FAILED. The fix below never trusts a cached read for this
decision: `_current_status` selects the bare status column (a Core-style
column select does not populate or consult the ORM identity map, so it
always reaches the database), and `_finalize_run` performs a single atomic
`UPDATE ... WHERE status = 'RUNNING'`, so a run that a concurrent
cancellation already moved out of RUNNING can never be overwritten no matter
what any cached Python object claims.

Security review (APEXTR-INFRA-023, CRITICAL-02): run_analysis_stage/
run_cio_stage each wrap their own LLM calls and persistence in try/except,
but their very first `advance_stage(...RUNNING)` call was not wrapped by
either them or (previously) this driver — if that commit itself raised (a
transient DB error), the exception propagated out of run_pipeline_stages
entirely, leaving the PipelineRun stuck in RUNNING forever: claim_next_queued_run
only ever looks at QUEUED rows, so nothing would ever pick it back up. Both
stage calls below are now wrapped so any unexpected exception still finalizes
the run to FAILED rather than orphaning it.
"""
import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.cio.service import run_cio_stage
from app.agents.directors.analyst_director import run_analysis_stage
from app.agents.directors.research_director import run_research_stage
from app.agents.directors.risk_director import run_risk_stage
from app.pipeline.models import PipelineRun
from app.pipeline.state_machine import PIPELINE_RUN_LIFECYCLE

logger = logging.getLogger(__name__)


async def claim_next_queued_run(session: AsyncSession) -> PipelineRun | None:
    row = (await session.execute(
        select(PipelineRun)
        .where(PipelineRun.status == "QUEUED")
        .order_by(PipelineRun.created_at.asc())
        .limit(1)
        .with_for_update(skip_locked=True)
    )).scalar_one_or_none()
    if row is None:
        return None

    now = datetime.now(UTC)
    row.status = PIPELINE_RUN_LIFECYCLE.transition(row.status, "RUNNING")
    row.started_at = now
    row.updated_at = now
    await session.commit()
    await session.refresh(row)
    return row


@dataclass(frozen=True)
class DriveRunResult:
    ok: bool
    final_status: str | None = None
    failure_reason: str | None = None


async def _rollback_best_effort(session: AsyncSession) -> None:
    """Best-effort recovery after a stage raised unexpectedly. The exception
    may have come from a failed DB commit (connection really is aborted and
    needs a rollback before further use) or from pure application code that
    never touched the database at all (nothing to roll back). Either way,
    this is cleanup on an already-broken path: if the rollback attempt
    itself fails, that must not prevent the more important next step
    (_finalize_run) from still trying to mark the run FAILED rather than
    leaving it stuck in RUNNING."""
    try:
        await session.rollback()
    except Exception:  # noqa: BLE001 — see docstring
        logger.exception("rollback after a stage exception also raised; continuing to finalize the run anyway")


async def _current_status(session: AsyncSession, run_id: uuid.UUID) -> str | None:
    # A bare column select (not the mapped entity) never consults or
    # populates the ORM identity map — it always issues a real SELECT, so a
    # concurrent commit from another session is guaranteed to be visible
    # here. See the CRITICAL-01 note in this module's docstring for why
    # session.get(PipelineRun, run_id) could not be trusted for this.
    row = (await session.execute(select(PipelineRun.status).where(PipelineRun.id == run_id))).first()
    return row[0] if row is not None else None


async def _finalize_run(session: AsyncSession, run_id: uuid.UUID, target_status: str) -> bool:
    """Atomically transitions the run to target_status only if it is still
    RUNNING. Returns False (without writing anything) if a concurrent
    cancel_run — or anything else — already moved it out of RUNNING; the
    caller must not treat that as an error to surface, only as "someone else
    already finalized this run."""
    now = datetime.now(UTC)
    result = await session.execute(
        update(PipelineRun)
        .where(PipelineRun.id == run_id, PipelineRun.status == "RUNNING")
        .values(status=target_status, completed_at=now, updated_at=now)
    )
    if result.rowcount == 0:
        await session.rollback()
        return False
    await session.commit()
    return True


async def run_pipeline_stages(
    session: AsyncSession, run_id: uuid.UUID, symbol: str, user_id: uuid.UUID | None = None
) -> DriveRunResult:
    status = await _current_status(session, run_id)
    if status != "RUNNING":
        return DriveRunResult(ok=False, final_status=status, failure_reason=f"run is not RUNNING (status={status})")

    try:
        analysis = await run_analysis_stage(session, run_id, symbol, user_id=user_id)
    except Exception as exc:  # noqa: BLE001 — a stage's own advance_stage(RUNNING) commit can itself raise; the run must not strand in RUNNING
        logger.exception("ANALYSIS stage raised unexpectedly for run %s", run_id)
        await _rollback_best_effort(session)
        await _finalize_run(session, run_id, "FAILED")
        return DriveRunResult(ok=False, final_status="FAILED", failure_reason=f"ANALYSIS stage raised: {type(exc).__name__}: {exc}")

    status = await _current_status(session, run_id)
    if status != "RUNNING":
        return DriveRunResult(ok=False, final_status=status, failure_reason="run left RUNNING during ANALYSIS")
    if not analysis.ok:
        await _finalize_run(session, run_id, "FAILED")
        return DriveRunResult(ok=False, final_status="FAILED", failure_reason=analysis.failure_reason)

    try:
        research = await run_research_stage(session, run_id, symbol, user_id=user_id)
    except Exception as exc:  # noqa: BLE001 — same rationale as the ANALYSIS leg above
        logger.exception("RESEARCH_DEBATE stage raised unexpectedly for run %s", run_id)
        await _rollback_best_effort(session)
        await _finalize_run(session, run_id, "FAILED")
        return DriveRunResult(ok=False, final_status="FAILED", failure_reason=f"RESEARCH_DEBATE stage raised: {type(exc).__name__}: {exc}")

    status = await _current_status(session, run_id)
    if status != "RUNNING":
        return DriveRunResult(ok=False, final_status=status, failure_reason="run left RUNNING during RESEARCH_DEBATE")
    if not research.ok:
        await _finalize_run(session, run_id, "FAILED")
        return DriveRunResult(ok=False, final_status="FAILED", failure_reason=research.failure_reason)

    try:
        risk = await run_risk_stage(session, run_id, symbol, user_id=user_id)
    except Exception as exc:  # noqa: BLE001 — same rationale as the ANALYSIS leg above
        logger.exception("RISK_APPROVAL stage raised unexpectedly for run %s", run_id)
        await _rollback_best_effort(session)
        await _finalize_run(session, run_id, "FAILED")
        return DriveRunResult(ok=False, final_status="FAILED", failure_reason=f"RISK_APPROVAL stage raised: {type(exc).__name__}: {exc}")

    status = await _current_status(session, run_id)
    if status != "RUNNING":
        return DriveRunResult(ok=False, final_status=status, failure_reason="run left RUNNING during RISK_APPROVAL")
    if not risk.ok:
        await _finalize_run(session, run_id, "FAILED")
        return DriveRunResult(ok=False, final_status="FAILED", failure_reason=risk.failure_reason)

    try:
        cio = await run_cio_stage(session, run_id, symbol, user_id=user_id)
    except Exception as exc:  # noqa: BLE001 — same rationale as the ANALYSIS leg above
        logger.exception("CIO_REVIEW stage raised unexpectedly for run %s", run_id)
        await _rollback_best_effort(session)
        await _finalize_run(session, run_id, "FAILED")
        return DriveRunResult(ok=False, final_status="FAILED", failure_reason=f"CIO_REVIEW stage raised: {type(exc).__name__}: {exc}")

    status = await _current_status(session, run_id)
    if status != "RUNNING":
        return DriveRunResult(ok=False, final_status=status, failure_reason="run left RUNNING during CIO_REVIEW")
    if not cio.ok or cio.recommendation is None:
        # cio.recommendation is typed Optional even when ok=True — a future
        # bug in run_cio_stage returning ok=True with no recommendation must
        # not raise an AttributeError below, which would itself become
        # another orphaned-RUNNING case rather than an honest FAILED.
        reason = cio.failure_reason or "CIO stage returned ok but no recommendation"
        await _finalize_run(session, run_id, "FAILED")
        return DriveRunResult(ok=False, final_status="FAILED", failure_reason=reason)

    final_status = "COMPLETED" if cio.recommendation.decision != "NO_TRADE" else "NO_TRADE"
    if not await _finalize_run(session, run_id, final_status):
        current = await _current_status(session, run_id)
        return DriveRunResult(ok=False, final_status=current, failure_reason="run left RUNNING before it could be finalized")
    return DriveRunResult(ok=True, final_status=final_status)
