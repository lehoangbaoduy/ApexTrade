"""Pipeline run driver — atomic claim + stage sequencing. Spec: APEXTR-INFRA-023.

claim_next_queued_run and run_pipeline_stages are the orchestration layer
that finally gives run_analysis_stage/run_cio_stage a production caller.
These tests exercise sequencing and cancellation-safety at the orchestrator
level, monkeypatching the stage functions themselves (already covered by
their own test files) rather than re-testing specialist/LLM internals here.

test_two_concurrent_claims_never_claim_the_same_run deliberately bypasses
the db_session fixture for a real, independently-committing connection pair
— mirrors test_concurrent_reservations_never_jointly_exceed_the_cap in
test_cost_service.py, the established pattern in this codebase for proving
a SELECT ... FOR UPDATE SKIP LOCKED / advisory-lock claim is actually
race-safe rather than just re-asserting sequential-call behavior.
"""
import asyncio
import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.agents.cio.service import CioStageResult
from app.agents.directors.analyst_director import AnalysisStageResult
from app.agents.directors.research_director import ResearchStageResult
from app.agents.directors.risk_director import RiskStageResult
from app.pipeline.driver import claim_next_queued_run, run_pipeline_stages
from app.pipeline.models import CioRecommendation, PipelineRun, PipelineStage
from app.pipeline.service import cancel_run, create_run
from tests.conftest import _test_database_url


async def _fake_research_ok(session, run_id, symbol, user_id=None):
    return ResearchStageResult(ok=True, synthesis=None)


async def _fake_risk_ok(session, run_id, symbol, user_id=None):
    return RiskStageResult(ok=True, synthesis=None, envelope=None)


def _make_recommendation(run_id, symbol, decision="NO_TRADE"):
    now = datetime.now(UTC)
    return CioRecommendation(
        id=uuid.uuid4(), run_id=run_id, symbol=symbol, decision=decision,
        instrument=None, candidate=None, confidence=55, thesis="stub thesis",
        director_contributions=[], supporting_evidence_ids=[], contradicting_evidence_ids=[],
        risk_summary=None, invalidation_conditions=[], exit_triggers=[],
        market_snapshot_id=None, actionable=False, stage_coverage={},
        generated_at=now, valid_until=None, created_at=now, updated_at=now,
    )


# --- claim_next_queued_run ---------------------------------------------------

@pytest.mark.asyncio
async def test_claim_next_queued_run_claims_the_oldest_queued_run(db_session):
    older = await create_run(db_session, symbol="AAPL", source="event")
    await asyncio.sleep(0.01)
    await create_run(db_session, symbol="MSFT", source="event")

    claimed = await claim_next_queued_run(db_session)

    assert claimed is not None
    assert claimed.id == older.id
    assert claimed.status == "RUNNING"
    assert claimed.started_at is not None


@pytest.mark.asyncio
async def test_claim_next_queued_run_returns_none_when_nothing_queued(db_session):
    assert await claim_next_queued_run(db_session) is None


@pytest.mark.asyncio
async def test_claim_next_queued_run_ignores_non_queued_runs(db_session):
    run = await create_run(db_session, symbol="AAPL", source="event")
    await cancel_run(db_session, run.id)

    assert await claim_next_queued_run(db_session) is None


@pytest.mark.asyncio
async def test_two_concurrent_claims_never_claim_the_same_run(_schema):
    engine = create_async_engine(_test_database_url())
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)

    async with sessionmaker() as setup_session:
        run = await create_run(setup_session, symbol="AAPL", source="event")
    run_id = run.id

    async def attempt():
        async with sessionmaker() as session:
            return await claim_next_queued_run(session)

    try:
        results = await asyncio.gather(attempt(), attempt())
        claimed = [r for r in results if r is not None]
        assert len(claimed) == 1
        assert claimed[0].id == run_id
    finally:
        async with sessionmaker() as session:
            await session.execute(text("DELETE FROM pipeline_stages"))
            await session.execute(text("DELETE FROM pipeline_runs"))
            await session.commit()
        await engine.dispose()


# --- run_pipeline_stages ------------------------------------------------------

@pytest.mark.asyncio
async def test_run_pipeline_stages_returns_early_when_run_is_not_running(db_session, monkeypatch):
    run = await create_run(db_session, symbol="AAPL", source="event")  # still QUEUED, not claimed

    async def fail_if_called(*args, **kwargs):
        raise AssertionError("stage function should not be called for a non-RUNNING run")

    monkeypatch.setattr("app.pipeline.driver.run_analysis_stage", fail_if_called)

    result = await run_pipeline_stages(db_session, run.id, "AAPL")

    assert result.ok is False


@pytest.mark.asyncio
async def test_run_pipeline_stages_drives_analysis_then_cio_to_no_trade_on_success(db_session, monkeypatch):
    run = await create_run(db_session, symbol="AAPL", source="event")
    await claim_next_queued_run(db_session)

    async def fake_analysis(session, run_id, symbol, user_id=None):
        return AnalysisStageResult(ok=True, synthesis=None)

    recommendation = _make_recommendation(run.id, "AAPL", decision="NO_TRADE")

    async def fake_cio(session, run_id, symbol, user_id=None):
        return CioStageResult(ok=True, recommendation=recommendation)

    monkeypatch.setattr("app.pipeline.driver.run_analysis_stage", fake_analysis)
    monkeypatch.setattr("app.pipeline.driver.run_research_stage", _fake_research_ok)
    monkeypatch.setattr("app.pipeline.driver.run_risk_stage", _fake_risk_ok)
    monkeypatch.setattr("app.pipeline.driver.run_cio_stage", fake_cio)

    result = await run_pipeline_stages(db_session, run.id, "AAPL")

    assert result.ok is True
    assert result.final_status == "NO_TRADE"
    refreshed = await db_session.get(PipelineRun, run.id)
    assert refreshed.status == "NO_TRADE"
    assert refreshed.completed_at is not None


@pytest.mark.asyncio
async def test_run_pipeline_stages_marks_run_failed_when_analysis_stage_fails(db_session, monkeypatch):
    run = await create_run(db_session, symbol="AAPL", source="event")
    await claim_next_queued_run(db_session)

    async def failing_analysis(session, run_id, symbol, user_id=None):
        return AnalysisStageResult(ok=False, synthesis=None, failure_reason="quorum not met")

    async def fail_if_called(*args, **kwargs):
        raise AssertionError("CIO stage should not run when analysis fails")

    monkeypatch.setattr("app.pipeline.driver.run_analysis_stage", failing_analysis)
    monkeypatch.setattr("app.pipeline.driver.run_cio_stage", fail_if_called)

    result = await run_pipeline_stages(db_session, run.id, "AAPL")

    assert result.ok is False
    assert result.final_status == "FAILED"
    refreshed = await db_session.get(PipelineRun, run.id)
    assert refreshed.status == "FAILED"


@pytest.mark.asyncio
async def test_run_pipeline_stages_marks_run_failed_when_research_stage_fails(db_session, monkeypatch):
    run = await create_run(db_session, symbol="AAPL", source="event")
    await claim_next_queued_run(db_session)

    async def fake_analysis(session, run_id, symbol, user_id=None):
        return AnalysisStageResult(ok=True, synthesis=None)

    async def failing_research(session, run_id, symbol, user_id=None):
        return ResearchStageResult(ok=False, synthesis=None, failure_reason="research quorum not met")

    async def fail_if_called(*args, **kwargs):
        raise AssertionError("CIO stage should not run when research fails")

    monkeypatch.setattr("app.pipeline.driver.run_analysis_stage", fake_analysis)
    monkeypatch.setattr("app.pipeline.driver.run_research_stage", failing_research)
    monkeypatch.setattr("app.pipeline.driver.run_cio_stage", fail_if_called)

    result = await run_pipeline_stages(db_session, run.id, "AAPL")

    assert result.ok is False
    assert result.final_status == "FAILED"
    refreshed = await db_session.get(PipelineRun, run.id)
    assert refreshed.status == "FAILED"


@pytest.mark.asyncio
async def test_run_pipeline_stages_marks_run_failed_when_research_stage_raises_unexpectedly(db_session, monkeypatch):
    # Same regression shape as the ANALYSIS/CIO_REVIEW legs above, now proven
    # for the middle stage too.
    run = await create_run(db_session, symbol="AAPL", source="event")
    run_id = run.id
    await claim_next_queued_run(db_session)

    async def fake_analysis(session, run_id, symbol, user_id=None):
        return AnalysisStageResult(ok=True, synthesis=None)

    async def raising_research(session, run_id, symbol, user_id=None):
        raise RuntimeError("simulated DB error during advance_stage commit")

    async def fail_if_called(*args, **kwargs):
        raise AssertionError("CIO stage should not run when research raised")

    monkeypatch.setattr("app.pipeline.driver.run_analysis_stage", fake_analysis)
    monkeypatch.setattr("app.pipeline.driver.run_research_stage", raising_research)
    monkeypatch.setattr("app.pipeline.driver.run_cio_stage", fail_if_called)

    result = await run_pipeline_stages(db_session, run_id, "AAPL")

    assert result.ok is False
    assert result.final_status == "FAILED"
    persisted_status = (await db_session.execute(
        select(PipelineRun.status).where(PipelineRun.id == run_id)
    )).scalar_one()
    assert persisted_status == "FAILED"


@pytest.mark.asyncio
async def test_run_pipeline_stages_marks_run_failed_when_risk_stage_fails(db_session, monkeypatch):
    run = await create_run(db_session, symbol="AAPL", source="event")
    await claim_next_queued_run(db_session)

    async def fake_analysis(session, run_id, symbol, user_id=None):
        return AnalysisStageResult(ok=True, synthesis=None)

    async def failing_risk(session, run_id, symbol, user_id=None):
        return RiskStageResult(ok=False, synthesis=None, envelope=None, failure_reason="risk quorum not met")

    async def fail_if_called(*args, **kwargs):
        raise AssertionError("CIO stage should not run when risk fails")

    monkeypatch.setattr("app.pipeline.driver.run_analysis_stage", fake_analysis)
    monkeypatch.setattr("app.pipeline.driver.run_research_stage", _fake_research_ok)
    monkeypatch.setattr("app.pipeline.driver.run_risk_stage", failing_risk)
    monkeypatch.setattr("app.pipeline.driver.run_cio_stage", fail_if_called)

    result = await run_pipeline_stages(db_session, run.id, "AAPL")

    assert result.ok is False
    assert result.final_status == "FAILED"
    refreshed = await db_session.get(PipelineRun, run.id)
    assert refreshed.status == "FAILED"


@pytest.mark.asyncio
async def test_run_pipeline_stages_marks_run_failed_when_risk_stage_raises_unexpectedly(db_session, monkeypatch):
    # Same regression shape as the ANALYSIS/RESEARCH_DEBATE/CIO_REVIEW legs.
    run = await create_run(db_session, symbol="AAPL", source="event")
    run_id = run.id
    await claim_next_queued_run(db_session)

    async def fake_analysis(session, run_id, symbol, user_id=None):
        return AnalysisStageResult(ok=True, synthesis=None)

    async def raising_risk(session, run_id, symbol, user_id=None):
        raise RuntimeError("simulated DB error during advance_stage commit")

    async def fail_if_called(*args, **kwargs):
        raise AssertionError("CIO stage should not run when risk raised")

    monkeypatch.setattr("app.pipeline.driver.run_analysis_stage", fake_analysis)
    monkeypatch.setattr("app.pipeline.driver.run_research_stage", _fake_research_ok)
    monkeypatch.setattr("app.pipeline.driver.run_risk_stage", raising_risk)
    monkeypatch.setattr("app.pipeline.driver.run_cio_stage", fail_if_called)

    result = await run_pipeline_stages(db_session, run_id, "AAPL")

    assert result.ok is False
    assert result.final_status == "FAILED"
    persisted_status = (await db_session.execute(
        select(PipelineRun.status).where(PipelineRun.id == run_id)
    )).scalar_one()
    assert persisted_status == "FAILED"


@pytest.mark.asyncio
async def test_run_pipeline_stages_marks_run_failed_when_cio_stage_fails(db_session, monkeypatch):
    run = await create_run(db_session, symbol="AAPL", source="event")
    await claim_next_queued_run(db_session)

    async def fake_analysis(session, run_id, symbol, user_id=None):
        return AnalysisStageResult(ok=True, synthesis=None)

    async def failing_cio(session, run_id, symbol, user_id=None):
        return CioStageResult(ok=False, recommendation=None, failure_reason="LLM call failed")

    monkeypatch.setattr("app.pipeline.driver.run_analysis_stage", fake_analysis)
    monkeypatch.setattr("app.pipeline.driver.run_research_stage", _fake_research_ok)
    monkeypatch.setattr("app.pipeline.driver.run_risk_stage", _fake_risk_ok)
    monkeypatch.setattr("app.pipeline.driver.run_cio_stage", failing_cio)

    result = await run_pipeline_stages(db_session, run.id, "AAPL")

    assert result.ok is False
    assert result.final_status == "FAILED"
    refreshed = await db_session.get(PipelineRun, run.id)
    assert refreshed.status == "FAILED"


@pytest.mark.asyncio
async def test_run_pipeline_stages_does_not_overwrite_a_run_canceled_between_stages(db_session, monkeypatch):
    run = await create_run(db_session, symbol="AAPL", source="event")
    await claim_next_queued_run(db_session)

    async def analysis_then_cancel(session, run_id, symbol, user_id=None):
        # Simulates a cancel request landing in another session/transaction
        # while the ANALYSIS stage was in flight.
        await cancel_run(session, run_id)
        return AnalysisStageResult(ok=True, synthesis=None)

    async def fail_if_called(*args, **kwargs):
        raise AssertionError("CIO stage should not run once the run was canceled")

    monkeypatch.setattr("app.pipeline.driver.run_analysis_stage", analysis_then_cancel)
    monkeypatch.setattr("app.pipeline.driver.run_cio_stage", fail_if_called)

    result = await run_pipeline_stages(db_session, run.id, "AAPL")

    assert result.ok is False
    assert result.final_status == "CANCELED"
    refreshed = await db_session.get(PipelineRun, run.id)
    assert refreshed.status == "CANCELED"
    stages = (await db_session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.stage == "CIO_REVIEW")
    )).scalar_one()
    assert stages.status == "SKIPPED"


@pytest.mark.asyncio
async def test_run_pipeline_stages_sets_completed_when_recommendation_is_actionable(db_session, monkeypatch):
    # Forward-looking: Phase 1's CIO always returns NO_TRADE today, but the
    # driver's status mapping must already honor an actionable decision
    # correctly so Phase 4's real CIO doesn't need this logic retrofitted.
    run = await create_run(db_session, symbol="AAPL", source="event")
    await claim_next_queued_run(db_session)

    async def fake_analysis(session, run_id, symbol, user_id=None):
        return AnalysisStageResult(ok=True, synthesis=None)

    recommendation = _make_recommendation(run.id, "AAPL", decision="BUY")

    async def fake_cio(session, run_id, symbol, user_id=None):
        return CioStageResult(ok=True, recommendation=recommendation)

    monkeypatch.setattr("app.pipeline.driver.run_analysis_stage", fake_analysis)
    monkeypatch.setattr("app.pipeline.driver.run_research_stage", _fake_research_ok)
    monkeypatch.setattr("app.pipeline.driver.run_risk_stage", _fake_risk_ok)
    monkeypatch.setattr("app.pipeline.driver.run_cio_stage", fake_cio)

    result = await run_pipeline_stages(db_session, run.id, "AAPL")

    assert result.ok is True
    assert result.final_status == "COMPLETED"


# --- security-review regressions (APEXTR-INFRA-023 finalize) ----------------

@pytest.mark.asyncio
async def test_run_pipeline_stages_marks_run_failed_when_analysis_stage_raises_unexpectedly(db_session, monkeypatch):
    # Regression (security review, CRITICAL-02): if run_analysis_stage's own
    # advance_stage(...RUNNING) commit raises (e.g. a transient DB error)
    # before this driver wraps the call, the exception propagated all the
    # way to the worker loop and the PipelineRun was left stuck in RUNNING
    # forever — claim_next_queued_run only ever looks at QUEUED rows, so
    # nothing would ever pick it back up.
    run = await create_run(db_session, symbol="AAPL", source="event")
    run_id = run.id  # captured now: see the comment below on why `run` itself can't be touched after this
    await claim_next_queued_run(db_session)

    async def raising_analysis(session, run_id, symbol, user_id=None):
        raise RuntimeError("simulated DB error during advance_stage commit")

    async def fail_if_called(*args, **kwargs):
        raise AssertionError("CIO stage should not run when analysis raised")

    monkeypatch.setattr("app.pipeline.driver.run_analysis_stage", raising_analysis)
    monkeypatch.setattr("app.pipeline.driver.run_cio_stage", fail_if_called)

    result = await run_pipeline_stages(db_session, run_id, "AAPL")

    assert result.ok is False
    assert result.final_status == "FAILED"
    # A bare column select against the captured run_id, never db_session.get()
    # or run.id: the exception path above calls session.rollback(), which
    # expires every object in the session — even touching `run.id` again
    # would try to reload that expired attribute, which under this fixture's
    # join_transaction_mode="create_savepoint" setup needs a fresh nested
    # SAVEPOINT, and that specific reload path hits an unrelated SQLAlchemy
    # async/greenlet interaction issue in this test fixture. A bare column
    # select against the plain UUID captured above sidesteps the ORM
    # identity map (and the reload) entirely.
    persisted_status = (await db_session.execute(
        select(PipelineRun.status).where(PipelineRun.id == run_id)
    )).scalar_one()
    assert persisted_status == "FAILED"


@pytest.mark.asyncio
async def test_run_pipeline_stages_marks_run_failed_when_cio_stage_raises_unexpectedly(db_session, monkeypatch):
    # Same regression as above, for the CIO_REVIEW leg.
    run = await create_run(db_session, symbol="AAPL", source="event")
    run_id = run.id  # captured now: see the comment on the ANALYSIS-leg test above
    await claim_next_queued_run(db_session)

    async def fake_analysis(session, run_id, symbol, user_id=None):
        return AnalysisStageResult(ok=True, synthesis=None)

    async def raising_cio(session, run_id, symbol, user_id=None):
        raise RuntimeError("simulated DB error during advance_stage commit")

    monkeypatch.setattr("app.pipeline.driver.run_analysis_stage", fake_analysis)
    monkeypatch.setattr("app.pipeline.driver.run_research_stage", _fake_research_ok)
    monkeypatch.setattr("app.pipeline.driver.run_risk_stage", _fake_risk_ok)
    monkeypatch.setattr("app.pipeline.driver.run_cio_stage", raising_cio)

    result = await run_pipeline_stages(db_session, run_id, "AAPL")

    assert result.ok is False
    assert result.final_status == "FAILED"
    persisted_status = (await db_session.execute(
        select(PipelineRun.status).where(PipelineRun.id == run_id)
    )).scalar_one()
    assert persisted_status == "FAILED"


@pytest.mark.asyncio
async def test_run_pipeline_stages_marks_run_failed_when_cio_ok_but_recommendation_is_none(db_session, monkeypatch):
    # Regression (security review, MEDIUM-01): CioStageResult.recommendation
    # is typed Optional even when ok=True — a future bug in run_cio_stage
    # returning ok=True with no recommendation must not raise an
    # AttributeError here, which would itself become another orphaned-RUNNING
    # case (CRITICAL-02) rather than an honest FAILED.
    run = await create_run(db_session, symbol="AAPL", source="event")
    await claim_next_queued_run(db_session)

    async def fake_analysis(session, run_id, symbol, user_id=None):
        return AnalysisStageResult(ok=True, synthesis=None)

    async def malformed_cio(session, run_id, symbol, user_id=None):
        return CioStageResult(ok=True, recommendation=None)

    monkeypatch.setattr("app.pipeline.driver.run_analysis_stage", fake_analysis)
    monkeypatch.setattr("app.pipeline.driver.run_research_stage", _fake_research_ok)
    monkeypatch.setattr("app.pipeline.driver.run_risk_stage", _fake_risk_ok)
    monkeypatch.setattr("app.pipeline.driver.run_cio_stage", malformed_cio)

    result = await run_pipeline_stages(db_session, run.id, "AAPL")

    assert result.ok is False
    assert result.final_status == "FAILED"


@pytest.mark.asyncio
async def test_run_pipeline_stages_does_not_overwrite_a_cross_session_cancel(_schema, monkeypatch):
    # Regression (security review, CRITICAL-01): the shared-session version
    # of this scenario (test_run_pipeline_stages_does_not_overwrite_a_run_canceled_between_stages
    # above) passed for the wrong reason — cancel_run and the driver's status
    # re-check shared one session's identity map, so the mutation was visible
    # "for free" regardless of whether the re-check actually hit the database.
    # The real production case is a cancel arriving through a completely
    # different session (a different HTTP request). With expire_on_commit=False,
    # session.get() on an already-loaded row returns the cached Python object
    # without re-querying, so the driver's original stale re-check could never
    # have seen a cross-session cancel — and _finalize_run's unconditional
    # UPDATE would silently overwrite CANCELED with NO_TRADE/COMPLETED/FAILED.
    # This test uses two fully independent sessions/connections, interleaved
    # via an asyncio.Event handshake, to prove the fix (a fresh read plus an
    # atomic `UPDATE ... WHERE status = 'RUNNING'`) actually closes that gap.
    engine = create_async_engine(_test_database_url())
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)

    async with sessionmaker() as setup_session:
        run = await create_run(setup_session, symbol="AAPL", source="event")
    run_id = run.id

    analysis_started = asyncio.Event()
    cancel_committed = asyncio.Event()

    async def slow_analysis(session, rid, symbol, user_id=None):
        analysis_started.set()
        await cancel_committed.wait()
        return AnalysisStageResult(ok=True, synthesis=None)

    async def fail_if_called(*args, **kwargs):
        raise AssertionError("CIO stage should not run after a cross-session cancel")

    monkeypatch.setattr("app.pipeline.driver.run_analysis_stage", slow_analysis)
    monkeypatch.setattr("app.pipeline.driver.run_cio_stage", fail_if_called)

    async def driver_task():
        async with sessionmaker() as driver_session:
            # Deliberately keep a live reference to the claimed row, exactly
            # like the real worker_main._drive_one_queued_run does with its
            # own `run` local — SQLAlchemy's identity map holds objects by
            # weak reference, so discarding this reference lets the row be
            # GC'd and _current_status silently falls back to a fresh SELECT,
            # masking the exact staleness bug this test exists to catch.
            claimed = await claim_next_queued_run(driver_session)
            return await run_pipeline_stages(driver_session, claimed.id, "AAPL")

    async def canceler_task():
        await analysis_started.wait()
        async with sessionmaker() as cancel_session:
            await cancel_run(cancel_session, run_id)
        cancel_committed.set()

    try:
        result, _ = await asyncio.gather(driver_task(), canceler_task())

        assert result.ok is False
        assert result.final_status == "CANCELED"

        async with sessionmaker() as verify_session:
            refreshed = await verify_session.get(PipelineRun, run_id)
            assert refreshed.status == "CANCELED"
    finally:
        async with sessionmaker() as session:
            await session.execute(text("DELETE FROM pipeline_stages"))
            await session.execute(text("DELETE FROM pipeline_runs"))
            await session.commit()
        await engine.dispose()
