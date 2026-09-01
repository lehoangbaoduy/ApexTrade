"""Pipeline orchestrator service — lifecycle/persistence only. Spec: APEXTR-INFRA-010."""
import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.agents.prompts import TOTAL_PROMPT_VERSION
from app.auth.models import User
from app.config_.service import get_or_create_org_config
from app.pipeline.models import PipelineRun, PipelineStage
from app.pipeline.service import (
    COALESCE_WINDOW_SECONDS,
    advance_stage,
    cancel_run,
    compute_config_revision,
    create_or_join_run,
    create_run,
    get_run,
    has_active_run,
    list_runs,
)
from tests.conftest import _test_database_url

REAL_STAGES = {"ANALYSIS", "RESEARCH_DEBATE", "RISK_APPROVAL", "CIO_REVIEW"}
NOT_IMPLEMENTED_STAGES = {"TRADE_CONSTRUCTION"}


@pytest.mark.asyncio
async def test_create_run_seeds_five_stages_with_honest_phase_1_statuses(db_session):
    run = await create_run(db_session, symbol="AAPL", source="manual")

    assert run.symbol == "AAPL"
    assert run.source == "manual"
    assert run.status == "QUEUED"
    # config_revision is a deterministic combination of org_config.revision
    # (1 for a fresh org config) and TOTAL_PROMPT_VERSION (APEXTR-INFRA-032),
    # not the raw revision value directly -- see the dedicated tests below.
    assert isinstance(run.config_revision, int)


def test_compute_config_revision_changes_when_prompt_version_changes():
    # PRD §15.4: a prompt-content change must be able to change
    # config_revision even when org_config.revision hasn't moved, so a run
    # started under a stale prompt version can't be silently coalesced with
    # one started under the new one.
    assert compute_config_revision(1, 1) != compute_config_revision(1, 2)


def test_compute_config_revision_changes_when_org_revision_changes():
    assert compute_config_revision(1, 1) != compute_config_revision(2, 1)


def test_compute_config_revision_is_deterministic():
    assert compute_config_revision(3, 5) == compute_config_revision(3, 5)


@pytest.mark.asyncio
async def test_create_run_config_revision_combines_org_revision_and_total_prompt_version(db_session):
    run = await create_run(db_session, symbol="AAPL", source="manual")
    org_config = await get_or_create_org_config(db_session)

    assert run.config_revision == compute_config_revision(org_config.revision, TOTAL_PROMPT_VERSION)

    rows = (await db_session.execute(select(PipelineStage).where(PipelineStage.run_id == run.id))).scalars().all()
    by_stage = {row.stage: row.status for row in rows}
    assert set(by_stage) == REAL_STAGES | NOT_IMPLEMENTED_STAGES
    for stage in REAL_STAGES:
        assert by_stage[stage] == "QUEUED"
    for stage in NOT_IMPLEMENTED_STAGES:
        assert by_stage[stage] == "NOT_IMPLEMENTED"


@pytest.mark.asyncio
async def test_create_run_defaults_user_id_to_none_for_scheduled_runs(db_session):
    run = await create_run(db_session, symbol="AAPL", source="scheduled")
    assert run.user_id is None


@pytest.mark.asyncio
async def test_get_run_returns_run_and_its_stages(db_session):
    created = await create_run(db_session, symbol="MSFT", source="manual")

    detail = await get_run(db_session, created.id)

    assert detail is not None
    assert detail.run.id == created.id
    assert len(detail.stages) == 5


@pytest.mark.asyncio
async def test_get_run_returns_none_for_unknown_run_id(db_session):
    detail = await get_run(db_session, uuid.uuid4())
    assert detail is None


@pytest.mark.asyncio
async def test_get_run_recommendation_is_none_when_cio_review_has_not_completed(db_session):
    created = await create_run(db_session, symbol="MSFT", source="manual")

    detail = await get_run(db_session, created.id)

    assert detail is not None
    assert detail.recommendation is None


@pytest.mark.asyncio
async def test_get_run_includes_the_cio_recommendation_when_one_exists(db_session):
    from app.pipeline.models import CioRecommendation

    created = await create_run(db_session, symbol="MSFT", source="manual")
    now = datetime.now(UTC)
    rec = CioRecommendation(
        id=uuid.uuid4(), run_id=created.id, symbol="MSFT", decision="NO_TRADE",
        instrument=None, candidate=None, confidence=70, thesis="Analyst division leans bullish.",
        director_contributions=[{"director_id": "analyst_dir", "weight_pct": 100, "stance": "BULLISH", "confidence": 70}],
        supporting_evidence_ids=["ev-1"], contradicting_evidence_ids=[], risk_summary=None,
        invalidation_conditions=[], exit_triggers=[], market_snapshot_id=None, actionable=False,
        stage_coverage={"ANALYSIS": "COMPLETED", "CIO_REVIEW": "COMPLETED"},
        generated_at=now, valid_until=None, created_at=now, updated_at=now,
    )
    db_session.add(rec)
    await db_session.commit()

    detail = await get_run(db_session, created.id)

    assert detail is not None
    assert detail.recommendation is not None
    assert detail.recommendation.id == rec.id
    assert detail.recommendation.decision == "NO_TRADE"
    assert detail.recommendation.actionable is False
    assert detail.recommendation.thesis == "Analyst division leans bullish."


@pytest.mark.asyncio
async def test_get_run_agent_runs_and_director_syntheses_are_empty_before_any_stage_completes(db_session):
    created = await create_run(db_session, symbol="MSFT", source="manual")

    detail = await get_run(db_session, created.id)

    assert detail is not None
    assert detail.agent_runs == []
    assert detail.director_syntheses == []


@pytest.mark.asyncio
async def test_get_run_includes_agent_runs_and_director_syntheses_for_this_run_only(db_session):
    from app.pipeline.models import AgentRun, DirectorSynthesis

    created = await create_run(db_session, symbol="MSFT", source="manual")
    other = await create_run(db_session, symbol="AAPL", source="manual")
    now = datetime.now(UTC)

    agent_run = AgentRun(
        id=uuid.uuid4(), run_id=created.id, agent_id="news", status="COMPLETED",
        output={"signal": "BULLISH"}, tokens_in=100, tokens_out=50, latency_ms=250.0,
        model="qwen2.5:7b", created_at=now, updated_at=now,
    )
    synthesis = DirectorSynthesis(
        id=uuid.uuid4(), run_id=created.id, director_id="analyst_dir", stance="NEUTRAL",
        confidence=60, agreement_pct=100, member_contributions=[], key_evidence_ids=[],
        key_conflicts=[], summary="Neutral read.", created_at=now, updated_at=now,
    )
    other_agent_run = AgentRun(
        id=uuid.uuid4(), run_id=other.id, agent_id="news", status="COMPLETED",
        output={"signal": "BEARISH"}, tokens_in=90, tokens_out=40, latency_ms=200.0,
        model="qwen2.5:7b", created_at=now, updated_at=now,
    )
    db_session.add_all([agent_run, synthesis, other_agent_run])
    await db_session.commit()

    detail = await get_run(db_session, created.id)

    assert detail is not None
    assert [a.id for a in detail.agent_runs] == [agent_run.id]
    assert [s.id for s in detail.director_syntheses] == [synthesis.id]


@pytest.mark.asyncio
async def test_list_runs_filters_by_symbol_and_orders_newest_first(db_session):
    first = await create_run(db_session, symbol="AAPL", source="manual")
    await create_run(db_session, symbol="TSLA", source="manual")
    second_aapl = await create_run(db_session, symbol="AAPL", source="manual")

    runs = await list_runs(db_session, symbol="AAPL")

    assert [r.id for r in runs] == [second_aapl.id, first.id]


@pytest.mark.asyncio
async def test_list_runs_without_symbol_returns_all_runs(db_session):
    await create_run(db_session, symbol="AAPL", source="manual")
    await create_run(db_session, symbol="TSLA", source="manual")

    runs = await list_runs(db_session)

    assert len(runs) == 2


@pytest.mark.asyncio
async def test_cancel_run_transitions_run_and_skips_non_terminal_stages(db_session):
    run = await create_run(db_session, symbol="AAPL", source="manual")

    result = await cancel_run(db_session, run.id)

    assert result.ok is True
    detail = await get_run(db_session, run.id)
    assert detail.run.status == "CANCELED"
    assert detail.run.completed_at is not None
    by_stage = {row.stage: row.status for row in detail.stages}
    for stage in REAL_STAGES:
        assert by_stage[stage] == "SKIPPED"
    for stage in NOT_IMPLEMENTED_STAGES:
        assert by_stage[stage] == "NOT_IMPLEMENTED"


@pytest.mark.asyncio
async def test_cancel_run_fails_for_unknown_run_id(db_session):
    result = await cancel_run(db_session, uuid.uuid4())
    assert result.ok is False
    assert result.reason is not None


@pytest.mark.asyncio
async def test_cancel_run_fails_for_a_run_already_terminal(db_session):
    run = await create_run(db_session, symbol="AAPL", source="manual")
    first = await cancel_run(db_session, run.id)
    assert first.ok is True

    second = await cancel_run(db_session, run.id)
    assert second.ok is False
    assert second.reason is not None


@pytest.mark.asyncio
async def test_advance_stage_transitions_and_sets_started_at(db_session):
    run = await create_run(db_session, symbol="AAPL", source="manual")

    result = await advance_stage(db_session, run.id, "ANALYSIS", "RUNNING")

    assert result.ok is True
    detail = await get_run(db_session, run.id)
    analysis = next(s for s in detail.stages if s.stage == "ANALYSIS")
    assert analysis.status == "RUNNING"
    assert analysis.started_at is not None
    assert analysis.completed_at is None


@pytest.mark.asyncio
async def test_advance_stage_sets_completed_at_and_detail_on_terminal_status(db_session):
    run = await create_run(db_session, symbol="AAPL", source="manual")
    await advance_stage(db_session, run.id, "ANALYSIS", "RUNNING")

    result = await advance_stage(db_session, run.id, "ANALYSIS", "COMPLETED", detail="4 specialists synthesized")

    assert result.ok is True
    detail = await get_run(db_session, run.id)
    analysis = next(s for s in detail.stages if s.stage == "ANALYSIS")
    assert analysis.status == "COMPLETED"
    assert analysis.completed_at is not None
    assert analysis.detail == "4 specialists synthesized"


@pytest.mark.asyncio
async def test_advance_stage_truncates_a_detail_string_longer_than_the_column_width(db_session):
    # Real bug found in APEXTR-INFRA-039 testing: a nested DBAPIError's own
    # repr (SQL + parameters) easily exceeds PipelineStage.detail's
    # String(500) column, and an untruncated write raised a SECOND
    # exception (StringDataRightTruncationError) that propagated out of
    # the caller's own except block uncaught — the stage was left stuck in
    # RUNNING instead of an honest FAILED. Any Director's exception message
    # could hit this, not just Risk's, so the fix belongs here once.
    run = await create_run(db_session, symbol="AAPL", source="manual")
    await advance_stage(db_session, run.id, "ANALYSIS", "RUNNING")
    overlong_detail = "x" * 600

    result = await advance_stage(db_session, run.id, "ANALYSIS", "FAILED", detail=overlong_detail)

    assert result.ok is True
    detail = await get_run(db_session, run.id)
    analysis = next(s for s in detail.stages if s.stage == "ANALYSIS")
    assert len(analysis.detail) <= 500


@pytest.mark.asyncio
async def test_advance_stage_rejects_an_invalid_transition(db_session):
    run = await create_run(db_session, symbol="AAPL", source="manual")

    result = await advance_stage(db_session, run.id, "ANALYSIS", "COMPLETED")

    assert result.ok is False
    assert result.reason is not None
    detail = await get_run(db_session, run.id)
    analysis = next(s for s in detail.stages if s.stage == "ANALYSIS")
    assert analysis.status == "QUEUED"


@pytest.mark.asyncio
async def test_advance_stage_rejects_transitioning_a_not_implemented_stage(db_session):
    run = await create_run(db_session, symbol="AAPL", source="manual")

    result = await advance_stage(db_session, run.id, "TRADE_CONSTRUCTION", "RUNNING")

    assert result.ok is False
    assert result.reason is not None


@pytest.mark.asyncio
async def test_advance_stage_fails_for_unknown_run_id(db_session):
    result = await advance_stage(db_session, uuid.uuid4(), "ANALYSIS", "RUNNING")
    assert result.ok is False
    assert result.reason is not None


@pytest.mark.asyncio
async def test_has_active_run_is_true_for_a_queued_run(db_session):
    await create_run(db_session, symbol="AAPL", source="manual")
    assert await has_active_run(db_session, "AAPL") is True


@pytest.mark.asyncio
async def test_has_active_run_is_true_for_a_running_run(db_session):
    run = await create_run(db_session, symbol="AAPL", source="manual")
    await advance_stage(db_session, run.id, "ANALYSIS", "RUNNING")
    assert await has_active_run(db_session, "AAPL") is True


@pytest.mark.asyncio
async def test_has_active_run_is_false_once_the_run_is_canceled(db_session):
    run = await create_run(db_session, symbol="AAPL", source="manual")
    await cancel_run(db_session, run.id)
    assert await has_active_run(db_session, "AAPL") is False


@pytest.mark.asyncio
async def test_has_active_run_is_false_for_a_symbol_with_no_runs(db_session):
    assert await has_active_run(db_session, "MSFT") is False


# --- create_or_join_run (PRD §15.4 coalescing) -------------------------------

@pytest.mark.asyncio
async def test_create_or_join_run_creates_a_new_run_when_nothing_matches(db_session):
    result = await create_or_join_run(db_session, symbol="AAPL", source="manual")

    assert result.joined is False
    assert result.run.status == "QUEUED"
    assert result.run.joined_run_id is None
    rows = (await db_session.execute(select(PipelineStage).where(PipelineStage.run_id == result.run.id))).scalars().all()
    assert len(rows) == 5  # normal create_run path — all five stages seeded


@pytest.mark.asyncio
async def test_create_or_join_run_joins_an_existing_fresh_matching_run(db_session):
    original = await create_run(db_session, symbol="AAPL", source="manual")

    result = await create_or_join_run(db_session, symbol="AAPL", source="manual")

    assert result.joined is True
    assert result.run.id != original.id
    assert result.run.status == "JOINED"
    assert result.run.joined_run_id == original.id
    assert result.run.completed_at is not None
    # A joined run is a request record only — no independent stage progress.
    rows = (await db_session.execute(select(PipelineStage).where(PipelineStage.run_id == result.run.id))).scalars().all()
    assert rows == []


@pytest.mark.asyncio
async def test_create_or_join_run_does_not_join_a_different_symbol(db_session):
    await create_run(db_session, symbol="AAPL", source="manual")

    result = await create_or_join_run(db_session, symbol="MSFT", source="manual")

    assert result.joined is False
    assert result.run.symbol == "MSFT"


@pytest.mark.asyncio
async def test_create_or_join_run_does_not_join_when_config_revision_has_changed(db_session):
    original = await create_run(db_session, symbol="AAPL", source="manual")

    org_config = await get_or_create_org_config(db_session)
    org_config.revision += 1
    await db_session.commit()

    result = await create_or_join_run(db_session, symbol="AAPL", source="manual")

    assert result.joined is False
    assert result.run.config_revision != original.config_revision


@pytest.mark.asyncio
async def test_create_or_join_run_does_not_join_a_run_outside_the_coalesce_window(db_session):
    original = await create_run(db_session, symbol="AAPL", source="manual")
    stale_created_at = datetime.now(UTC) - timedelta(seconds=COALESCE_WINDOW_SECONDS + 5)
    await db_session.execute(
        PipelineRun.__table__.update().where(PipelineRun.id == original.id).values(created_at=stale_created_at)
    )
    await db_session.commit()

    result = await create_or_join_run(db_session, symbol="AAPL", source="manual")

    assert result.joined is False


@pytest.mark.asyncio
async def test_create_or_join_run_does_not_join_a_terminal_run(db_session):
    original = await create_run(db_session, symbol="AAPL", source="manual")
    await cancel_run(db_session, original.id)

    result = await create_or_join_run(db_session, symbol="AAPL", source="manual")

    assert result.joined is False


@pytest.mark.asyncio
async def test_create_or_join_run_preserves_the_new_requests_own_source_and_user(db_session):
    await create_run(db_session, symbol="AAPL", source="manual")
    joining_user = User(
        id=uuid.uuid4(), email="coalesce-test@example.com", password_hash="x", created_at=datetime.now(UTC),
    )
    db_session.add(joining_user)
    await db_session.commit()

    result = await create_or_join_run(db_session, symbol="AAPL", source="manual", user_id=joining_user.id)

    assert result.joined is True
    assert result.run.user_id == joining_user.id


@pytest.mark.asyncio
async def test_two_concurrent_create_or_join_run_calls_never_both_create_originals(_schema):
    # Same TOCTOU shape already found and fixed twice elsewhere this session
    # (reserve_spend's pg_advisory_xact_lock in cost/service.py; claim_next_queued_run's
    # SELECT...FOR UPDATE SKIP LOCKED in pipeline/driver.py): _find_coalescable_run
    # is a plain, unlocked SELECT. Two concurrent calls for the same symbol with
    # nothing else queued yet would both see "no match" under READ COMMITTED
    # (neither has committed yet) and both call create_run — spawning two
    # independent, both-billing runs instead of one joining the other, which
    # defeats coalescing's entire cost-avoidance purpose under the exact
    # concurrent-request scenario (double-click, two users) it exists for.
    # Uses two genuinely independent sessions/connections (not the shared,
    # rolled-back db_session fixture) to actually exercise the race.
    engine = create_async_engine(_test_database_url())
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)

    async def attempt():
        async with sessionmaker() as session:
            return await create_or_join_run(session, symbol="AAPL", source="manual")

    try:
        results = await asyncio.gather(attempt(), attempt())
        originals = [r for r in results if not r.joined]
        joined = [r for r in results if r.joined]
        assert len(originals) == 1
        assert len(joined) == 1
        assert joined[0].run.joined_run_id == originals[0].run.id
    finally:
        async with sessionmaker() as session:
            await session.execute(text("DELETE FROM pipeline_stages"))
            await session.execute(text("DELETE FROM pipeline_runs"))
            await session.commit()
        await engine.dispose()