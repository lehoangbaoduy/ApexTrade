"""Pipeline persistence tables — PRD §12.1/12.2/12.5/12.6. Spec: APEXTR-INFRA-009."""
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.pipeline.models import (
    AgentRun,
    CioRecommendation,
    DirectorSynthesis,
    PipelineRun,
    PipelineStage,
)


def _now():
    return datetime.now(UTC)


@pytest.mark.asyncio
async def test_pipeline_run_round_trips_with_nullable_fields_unset(db_session):
    run = PipelineRun(
        id=uuid.uuid4(), symbol="AAPL", source="manual", status="QUEUED", config_revision=1,
        created_at=_now(), updated_at=_now(),
    )
    db_session.add(run)
    await db_session.flush()

    row = (await db_session.execute(select(PipelineRun).where(PipelineRun.id == run.id))).scalar_one()
    assert row.symbol == "AAPL"
    assert row.status == "QUEUED"
    assert row.market_snapshot_id is None
    assert row.joined_run_id is None
    assert row.user_id is None
    assert row.started_at is None
    assert row.completed_at is None


@pytest.mark.asyncio
async def test_pipeline_run_joined_run_id_self_references_another_run(db_session):
    original = PipelineRun(
        id=uuid.uuid4(), symbol="AAPL", source="scheduled", status="RUNNING", config_revision=1,
        created_at=_now(), updated_at=_now(),
    )
    db_session.add(original)
    await db_session.flush()

    joiner = PipelineRun(
        id=uuid.uuid4(), symbol="AAPL", source="manual", status="RUNNING", config_revision=1,
        joined_run_id=original.id, created_at=_now(), updated_at=_now(),
    )
    db_session.add(joiner)
    await db_session.flush()

    row = (await db_session.execute(select(PipelineRun).where(PipelineRun.id == joiner.id))).scalar_one()
    assert row.joined_run_id == original.id


@pytest.mark.asyncio
async def test_pipeline_stage_rejects_duplicate_stage_for_the_same_run(db_session):
    run = PipelineRun(
        id=uuid.uuid4(), symbol="AAPL", source="manual", status="QUEUED", config_revision=1,
        created_at=_now(), updated_at=_now(),
    )
    db_session.add(run)
    await db_session.flush()

    db_session.add(PipelineStage(
        id=uuid.uuid4(), run_id=run.id, stage="ANALYSIS", status="QUEUED",
        created_at=_now(), updated_at=_now(),
    ))
    await db_session.flush()

    db_session.add(PipelineStage(
        id=uuid.uuid4(), run_id=run.id, stage="ANALYSIS", status="QUEUED",
        created_at=_now(), updated_at=_now(),
    ))
    with pytest.raises(IntegrityError):
        await db_session.flush()


@pytest.mark.asyncio
async def test_pipeline_stage_allows_the_five_distinct_stages_for_one_run(db_session):
    run = PipelineRun(
        id=uuid.uuid4(), symbol="AAPL", source="manual", status="QUEUED", config_revision=1,
        created_at=_now(), updated_at=_now(),
    )
    db_session.add(run)
    await db_session.flush()

    stages = ["ANALYSIS", "RESEARCH_DEBATE", "RISK_APPROVAL", "TRADE_CONSTRUCTION", "CIO_REVIEW"]
    for stage in stages:
        status = "QUEUED" if stage == "ANALYSIS" else "NOT_IMPLEMENTED"
        db_session.add(PipelineStage(
            id=uuid.uuid4(), run_id=run.id, stage=stage, status=status,
            created_at=_now(), updated_at=_now(),
        ))
    await db_session.flush()

    rows = (await db_session.execute(select(PipelineStage).where(PipelineStage.run_id == run.id))).scalars().all()
    assert {row.stage for row in rows} == set(stages)


@pytest.mark.asyncio
async def test_agent_run_round_trips_with_real_token_usage(db_session):
    run = PipelineRun(
        id=uuid.uuid4(), symbol="AAPL", source="manual", status="RUNNING", config_revision=1,
        created_at=_now(), updated_at=_now(),
    )
    db_session.add(run)
    await db_session.flush()

    agent_run = AgentRun(
        id=uuid.uuid4(), run_id=run.id, agent_id="news_analyst", status="COMPLETED",
        output={"signal": 0.4}, tokens_in=120, tokens_out=340, latency_ms=812.5, model="qwen3:8b-q4_K_M",
        created_at=_now(), updated_at=_now(),
    )
    db_session.add(agent_run)
    await db_session.flush()

    row = (await db_session.execute(select(AgentRun).where(AgentRun.id == agent_run.id))).scalar_one()
    assert row.tokens_in == 120
    assert row.output == {"signal": 0.4}


@pytest.mark.asyncio
async def test_director_synthesis_round_trips_json_fields(db_session):
    run = PipelineRun(
        id=uuid.uuid4(), symbol="AAPL", source="manual", status="RUNNING", config_revision=1,
        created_at=_now(), updated_at=_now(),
    )
    db_session.add(run)
    await db_session.flush()

    synthesis = DirectorSynthesis(
        id=uuid.uuid4(), run_id=run.id, director_id="analyst_director", stance="BULLISH",
        confidence=72, agreement_pct=80, member_contributions=[{"agent_id": "news_analyst", "weight": 0.3}],
        key_evidence_ids=["ev-1", "ev-2"], key_conflicts=[], summary="Analyst division leans bullish.",
        created_at=_now(), updated_at=_now(),
    )
    db_session.add(synthesis)
    await db_session.flush()

    row = (await db_session.execute(select(DirectorSynthesis).where(DirectorSynthesis.id == synthesis.id))).scalar_one()
    assert row.key_evidence_ids == ["ev-1", "ev-2"]
    assert row.member_contributions == [{"agent_id": "news_analyst", "weight": 0.3}]


@pytest.mark.asyncio
async def test_cio_recommendation_enforces_one_row_per_run(db_session):
    run = PipelineRun(
        id=uuid.uuid4(), symbol="AAPL", source="manual", status="RUNNING", config_revision=1,
        created_at=_now(), updated_at=_now(),
    )
    db_session.add(run)
    await db_session.flush()

    first = CioRecommendation(
        id=uuid.uuid4(), run_id=run.id, symbol="AAPL", decision="NO_TRADE", confidence=55,
        thesis="Analysis-only preview.", director_contributions=[], supporting_evidence_ids=[],
        contradicting_evidence_ids=[], invalidation_conditions=[], exit_triggers=[],
        actionable=False, stage_coverage={"ANALYSIS": "COMPLETED"}, generated_at=_now(),
        created_at=_now(), updated_at=_now(),
    )
    db_session.add(first)
    await db_session.flush()

    second = CioRecommendation(
        id=uuid.uuid4(), run_id=run.id, symbol="AAPL", decision="NO_TRADE", confidence=55,
        thesis="Duplicate.", director_contributions=[], supporting_evidence_ids=[],
        contradicting_evidence_ids=[], invalidation_conditions=[], exit_triggers=[],
        actionable=False, stage_coverage={"ANALYSIS": "COMPLETED"}, generated_at=_now(),
        created_at=_now(), updated_at=_now(),
    )
    db_session.add(second)
    with pytest.raises(IntegrityError):
        await db_session.flush()
