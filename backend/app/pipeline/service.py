"""Pipeline orchestrator — lifecycle/persistence only (PRD D14, Engineering
Handoff §10). Spec: APEXTR-INFRA-010.

No real specialist/Director/CIO work happens here — that's M5/M6. This
module only creates/reads/cancels runs and drives stage transitions through
the state machines from APEXTR-INFRA-009.
"""
import uuid
import zlib
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.prompts import TOTAL_PROMPT_VERSION
from app.config_.service import get_or_create_org_config
from app.pipeline.models import AgentRun, CioRecommendation, DirectorSynthesis, PipelineRun, PipelineStage
from app.pipeline.state_machine import PIPELINE_RUN_LIFECYCLE, PIPELINE_STAGE_LIFECYCLE

# PRD §15.4: a new run request joins an existing fresh run only if symbol +
# config_revision + market/input snapshot version match, it started within
# ~60s, and context/directives are equivalent.
COALESCE_WINDOW_SECONDS = 60

# Prefix for the per-symbol advisory lock in create_or_join_run. Without
# this, two concurrent requests for the same symbol (double-click, two
# users) would both run _find_coalescable_run's plain SELECT under READ
# COMMITTED, both see "no match" since neither has committed yet, and both
# call create_run — spawning two independent, both-billing runs instead of
# one joining the other. Same TOCTOU shape as reserve_spend's monthly-cap
# check (cost/service.py) and claim_next_queued_run's row claim
# (pipeline/driver.py), fixed the same way: serialize the
# check-then-decide-then-insert sequence with pg_advisory_xact_lock so the
# second concurrent caller sees what the first one committed.
_COALESCE_LOCK_KEY_PREFIX = "apextrade_pipeline_coalesce"

# PRD D14's five visible stages. ANALYSIS, RESEARCH_DEBATE, and CIO_REVIEW
# get real work by Phase 2 M3 and are seeded QUEUED; the rest are genuinely
# unbuilt until Phases 3-4 and are seeded NOT_IMPLEMENTED, a state with no
# outgoing transitions — an honest "not yet" per the app/market/router.py
# IMPLEMENTED_PROVIDERS precedent, never a fabricated QUEUED.
STAGES_IMPLEMENTED_THIS_PHASE = {"ANALYSIS", "RESEARCH_DEBATE", "RISK_APPROVAL", "CIO_REVIEW"}
ALL_STAGES = ("ANALYSIS", "RESEARCH_DEBATE", "RISK_APPROVAL", "TRADE_CONSTRUCTION", "CIO_REVIEW")

TERMINAL_STAGE_STATUSES = {"COMPLETED", "FAILED", "SKIPPED"}


def compute_config_revision(org_revision: int, prompt_version: int) -> int:
    """Combines org_config.revision with the aggregate specialist/Director/
    CIO prompt version (APEXTR-INFRA-032) so config_revision changes
    whenever either changes — PRD §15.4 requires this, since a bare
    org_revision integer let a run started under a stale prompt silently
    coalesce with one built against a newer, incompatible prompt.

    CRC32 has no realistic overflow ceiling (unlike revision * N + version,
    which risks int32 overflow after ~2000 org-config revisions). The
    unsigned CRC32 result is remapped into Postgres int4's signed range
    since config_revision is only ever compared for equality, never ordered.
    """
    unsigned = zlib.crc32(f"{org_revision}:{prompt_version}".encode())
    return unsigned - 2**32 if unsigned >= 2**31 else unsigned


async def create_run(
    session: AsyncSession, symbol: str, source: str, user_id: uuid.UUID | None = None
) -> PipelineRun:
    org_config = await get_or_create_org_config(session)
    now = datetime.now(UTC)

    run = PipelineRun(
        id=uuid.uuid4(), symbol=symbol, source=source, status="QUEUED",
        config_revision=compute_config_revision(org_config.revision, TOTAL_PROMPT_VERSION),
        user_id=user_id, created_at=now, updated_at=now,
    )
    session.add(run)
    await session.flush()

    for stage in ALL_STAGES:
        status = "QUEUED" if stage in STAGES_IMPLEMENTED_THIS_PHASE else "NOT_IMPLEMENTED"
        session.add(PipelineStage(
            id=uuid.uuid4(), run_id=run.id, stage=stage, status=status, created_at=now, updated_at=now,
        ))

    await session.commit()
    await session.refresh(run)
    return run


async def _find_coalescable_run(
    session: AsyncSession, symbol: str, config_revision: int, market_snapshot_id: uuid.UUID | None
) -> PipelineRun | None:
    cutoff = datetime.now(UTC) - timedelta(seconds=COALESCE_WINDOW_SECONDS)
    stmt = (
        select(PipelineRun)
        .where(
            PipelineRun.symbol == symbol,
            PipelineRun.status.in_(ACTIVE_RUN_STATUSES),
            PipelineRun.config_revision == config_revision,
            PipelineRun.created_at >= cutoff,
        )
        .order_by(PipelineRun.created_at.desc())
        .limit(1)
    )
    # market_snapshot_id has no MarketSnapshot mechanism yet this phase, so
    # it is always None on both sides — a real value is nullable in the
    # ORM sense, meaning `== None` must be expressed with `.is_(None)`.
    if market_snapshot_id is None:
        stmt = stmt.where(PipelineRun.market_snapshot_id.is_(None))
    else:
        stmt = stmt.where(PipelineRun.market_snapshot_id == market_snapshot_id)
    return (await session.execute(stmt)).scalar_one_or_none()


async def lock_symbol_for_run_creation(session: AsyncSession, symbol: str) -> None:
    """Serializes any run-creation decision for this symbol against every
    other caller of this function, for the rest of the current transaction.

    Security review (APEXTR-INFRA-024): originally inlined inside
    create_or_join_run only, which meant it serialized on-demand requests
    against each other but not against the scheduler's own separate
    has_active_run-then-create_run sequence in scheduler/monitor.py — a
    material-move-triggered scheduler run and a user's on-demand request for
    the same symbol at the same moment could each see "nothing active yet"
    under READ COMMITTED and both create an independent, both-billing run.
    Extracted as a shared primitive so both call sites serialize on the same
    lock; each caller is still responsible for ending its own transaction
    (commit or rollback) promptly once its decision is made, so the lock
    doesn't outlive the specific check-then-act it protects.
    """
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
        {"key": f"{_COALESCE_LOCK_KEY_PREFIX}:{symbol}"},
    )


@dataclass(frozen=True)
class CreateOrJoinResult:
    run: PipelineRun
    joined: bool


async def create_or_join_run(
    session: AsyncSession, symbol: str, source: str, user_id: uuid.UUID | None = None
) -> CreateOrJoinResult:
    """PRD §15.4 coalescing entry point for a new run request. Joins an
    existing fresh matching run instead of spawning a duplicate
    Claude-charging run when one exists within COALESCE_WINDOW_SECONDS.

    "Context/directives equivalence" from §15.4 has nothing to compare yet
    this phase — no Operator Directive mechanism exists (that's PRD §20.4,
    unbuilt) — so it is vacuously satisfied for every request until that
    mechanism lands.
    """
    # get_or_create_org_config commits internally on the very first-ever call
    # (to resolve its own creation race) — called here, before the advisory
    # lock below, so that early commit can't end the transaction and
    # silently release the lock before the check-then-insert sequence it's
    # meant to protect. Mirrors reserve_spend's identical ordering rationale
    # in cost/service.py.
    org_config = await get_or_create_org_config(session)
    config_revision = compute_config_revision(org_config.revision, TOTAL_PROMPT_VERSION)
    market_snapshot_id = None  # Phase 1: no MarketSnapshot mechanism yet (see PipelineRun.market_snapshot_id)

    await lock_symbol_for_run_creation(session, symbol)

    match = await _find_coalescable_run(session, symbol, config_revision, market_snapshot_id)
    if match is None:
        run = await create_run(session, symbol=symbol, source=source, user_id=user_id)
        return CreateOrJoinResult(run=run, joined=False)

    now = datetime.now(UTC)
    joined_run = PipelineRun(
        id=uuid.uuid4(), symbol=symbol, source=source,
        # Set directly at creation, not via PIPELINE_RUN_LIFECYCLE.transition:
        # this row never was QUEUED — it is a request record only, pointing
        # at joined_run_id for where the real work is happening. No
        # PipelineStage rows are created for it (nothing progresses
        # independently under this row).
        status="JOINED", config_revision=config_revision, market_snapshot_id=market_snapshot_id,
        joined_run_id=match.id, user_id=user_id, started_at=None, completed_at=now,
        created_at=now, updated_at=now,
    )
    session.add(joined_run)
    await session.commit()
    await session.refresh(joined_run)
    return CreateOrJoinResult(run=joined_run, joined=True)


@dataclass(frozen=True)
class PipelineRunDetail:
    run: PipelineRun
    stages: list[PipelineStage]
    recommendation: CioRecommendation | None
    agent_runs: list[AgentRun]
    director_syntheses: list[DirectorSynthesis]


async def get_run(session: AsyncSession, run_id: uuid.UUID) -> PipelineRunDetail | None:
    run = await session.get(PipelineRun, run_id)
    if run is None:
        return None
    stages = (await session.execute(select(PipelineStage).where(PipelineStage.run_id == run_id))).scalars().all()
    # At most one row per run (CioRecommendation.run_id is unique) — None
    # until CIO_REVIEW has actually completed and produced one (M6).
    recommendation = (await session.execute(
        select(CioRecommendation).where(CioRecommendation.run_id == run_id)
    )).scalar_one_or_none()
    # APEXTR-INFRA-036: exposes every specialist/Director row produced for
    # this run so far -- empty lists before ANALYSIS completes, not an error.
    agent_runs = (await session.execute(select(AgentRun).where(AgentRun.run_id == run_id))).scalars().all()
    director_syntheses = (await session.execute(
        select(DirectorSynthesis).where(DirectorSynthesis.run_id == run_id)
    )).scalars().all()
    return PipelineRunDetail(
        run=run, stages=list(stages), recommendation=recommendation,
        agent_runs=list(agent_runs), director_syntheses=list(director_syntheses),
    )


ACTIVE_RUN_STATUSES = ("QUEUED", "RUNNING")


async def has_active_run(session: AsyncSession, symbol: str) -> bool:
    """True if a non-terminal run already exists for this symbol. create_run
    has no dedup/coalescing logic (deferred to a later milestone), so callers
    that create runs on a recurring cadence (the M4 scheduler) must check this
    first or they'll flood pipeline_runs with a duplicate every cycle."""
    row = (await session.execute(
        select(PipelineRun.id).where(PipelineRun.symbol == symbol, PipelineRun.status.in_(ACTIVE_RUN_STATUSES))
    )).first()
    return row is not None


async def list_runs(session: AsyncSession, symbol: str | None = None, limit: int = 50) -> list[PipelineRun]:
    stmt = select(PipelineRun).order_by(PipelineRun.created_at.desc()).limit(limit)
    if symbol is not None:
        stmt = stmt.where(PipelineRun.symbol == symbol)
    return list((await session.execute(stmt)).scalars().all())


@dataclass(frozen=True)
class CancelResult:
    ok: bool
    reason: str | None = None


async def cancel_run(session: AsyncSession, run_id: uuid.UUID) -> CancelResult:
    run = await session.get(PipelineRun, run_id)
    if run is None:
        return CancelResult(ok=False, reason="run not found")
    if not PIPELINE_RUN_LIFECYCLE.is_valid(run.status, "CANCELED"):
        return CancelResult(ok=False, reason=f"cannot cancel a run in status {run.status}")

    now = datetime.now(UTC)
    run.status = PIPELINE_RUN_LIFECYCLE.transition(run.status, "CANCELED")
    run.completed_at = now
    run.updated_at = now

    stages = (await session.execute(select(PipelineStage).where(PipelineStage.run_id == run_id))).scalars().all()
    for stage in stages:
        if PIPELINE_STAGE_LIFECYCLE.is_valid(stage.status, "SKIPPED"):
            stage.status = PIPELINE_STAGE_LIFECYCLE.transition(stage.status, "SKIPPED")
            stage.completed_at = now
            stage.updated_at = now

    await session.commit()
    return CancelResult(ok=True)


@dataclass(frozen=True)
class AdvanceStageResult:
    ok: bool
    reason: str | None = None


async def advance_stage(
    session: AsyncSession,
    run_id: uuid.UUID,
    stage: str,
    target_status: str,
    detail: str | None = None,
    payload_ref: uuid.UUID | None = None,
) -> AdvanceStageResult:
    row = (await session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run_id, PipelineStage.stage == stage)
    )).scalar_one_or_none()
    if row is None:
        return AdvanceStageResult(ok=False, reason="stage not found for this run")
    if not PIPELINE_STAGE_LIFECYCLE.is_valid(row.status, target_status):
        return AdvanceStageResult(
            ok=False, reason=f"cannot transition stage {stage} from {row.status} to {target_status}"
        )

    now = datetime.now(UTC)
    row.status = PIPELINE_STAGE_LIFECYCLE.transition(row.status, target_status)
    if detail is not None:
        # PipelineStage.detail is String(500); callers occasionally pass a
        # full exception repr (e.g. a nested DBAPIError message) that can run
        # well past that width. Truncating here, not at each call site, is
        # what keeps a stage failure an honest FAILED row instead of a second
        # StringDataRightTruncationError raised out of this function itself.
        row.detail = detail if len(detail) <= 500 else detail[:497] + "..."
    if payload_ref is not None:
        row.payload_ref = payload_ref
    if target_status == "RUNNING" and row.started_at is None:
        row.started_at = now
    if target_status in TERMINAL_STAGE_STATUSES:
        row.completed_at = now
    row.updated_at = now

    await session.commit()
    return AdvanceStageResult(ok=True)
