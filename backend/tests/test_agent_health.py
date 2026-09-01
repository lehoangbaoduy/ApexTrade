"""Real per-agent health status — derived from existing AgentRun/DirectorSynthesis
rows, never fabricated for an agent with no real history. Spec: APEXTR-API-001."""
import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.agents.health import HEALTH_FRESHNESS_WINDOW, get_agent_health
from app.pipeline.models import AgentRun, DirectorSynthesis
from app.pipeline.service import create_run


def _agent_run(run_id, agent_id, status, created_at):
    return AgentRun(
        id=uuid.uuid4(), run_id=run_id, agent_id=agent_id, status=status,
        output={"error": "boom"} if status == "FAILED" else {"rating": "BULLISH"},
        created_at=created_at, updated_at=created_at,
    )


def _director_synthesis(run_id, director_id, created_at):
    return DirectorSynthesis(
        id=uuid.uuid4(), run_id=run_id, director_id=director_id, stance="BULLISH", confidence=70,
        agreement_pct=100, member_contributions=[], key_evidence_ids=[], key_conflicts=[],
        summary="s", created_at=created_at, updated_at=created_at,
    )


@pytest.mark.asyncio
async def test_specialist_with_no_runs_is_not_connected(db_session):
    health = await get_agent_health(db_session, specialist_ids=["news"], director_ids=[])

    assert health["news"].status == "NOT_CONNECTED"
    assert health["news"].last_seen_at is None


@pytest.mark.asyncio
async def test_specialist_with_a_recent_completed_run_is_active(db_session):
    run = await create_run(db_session, symbol="AAPL", source="manual")
    now = datetime.now(UTC)
    db_session.add(_agent_run(run.id, "news", "COMPLETED", now))
    await db_session.commit()

    health = await get_agent_health(db_session, specialist_ids=["news"], director_ids=[], as_of=now)

    assert health["news"].status == "ACTIVE"
    assert health["news"].last_seen_at == now


@pytest.mark.asyncio
async def test_specialist_whose_latest_run_failed_is_degraded(db_session):
    run = await create_run(db_session, symbol="AAPL", source="manual")
    now = datetime.now(UTC)
    db_session.add(_agent_run(run.id, "tech", "FAILED", now))
    await db_session.commit()

    health = await get_agent_health(db_session, specialist_ids=["tech"], director_ids=[], as_of=now)

    assert health["tech"].status == "DEGRADED"


@pytest.mark.asyncio
async def test_specialist_whose_only_run_is_stale_is_not_connected(db_session):
    run = await create_run(db_session, symbol="AAPL", source="manual")
    now = datetime.now(UTC)
    stale_at = now - HEALTH_FRESHNESS_WINDOW - timedelta(minutes=1)
    db_session.add(_agent_run(run.id, "macro", "COMPLETED", stale_at))
    await db_session.commit()

    health = await get_agent_health(db_session, specialist_ids=["macro"], director_ids=[], as_of=now)

    assert health["macro"].status == "NOT_CONNECTED"


@pytest.mark.asyncio
async def test_a_not_implemented_run_is_not_connected_not_degraded(db_session):
    # flow (PAUSED per SPECIALIST_MODES) genuinely gets a NOT_IMPLEMENTED
    # AgentRun row every run, per the honest-accounting precedent in
    # specialists/service.py — that must never read as "Degraded" (which
    # implies something is actually broken), only "Not Connected".
    run = await create_run(db_session, symbol="AAPL", source="manual")
    now = datetime.now(UTC)
    db_session.add(_agent_run(run.id, "flow", "NOT_IMPLEMENTED", now))
    await db_session.commit()

    health = await get_agent_health(db_session, specialist_ids=["flow"], director_ids=[], as_of=now)

    assert health["flow"].status == "NOT_CONNECTED"


@pytest.mark.asyncio
async def test_specialist_health_reflects_the_most_recent_run_not_an_earlier_one(db_session):
    run = await create_run(db_session, symbol="AAPL", source="manual")
    now = datetime.now(UTC)
    earlier = now - timedelta(minutes=10)
    db_session.add(_agent_run(run.id, "news", "FAILED", earlier))
    db_session.add(_agent_run(run.id, "news", "COMPLETED", now))
    await db_session.commit()

    health = await get_agent_health(db_session, specialist_ids=["news"], director_ids=[], as_of=now)

    assert health["news"].status == "ACTIVE"


@pytest.mark.asyncio
async def test_director_with_no_synthesis_is_not_connected(db_session):
    health = await get_agent_health(db_session, specialist_ids=[], director_ids=["analyst_dir"])

    assert health["analyst_dir"].status == "NOT_CONNECTED"


@pytest.mark.asyncio
async def test_director_with_a_recent_synthesis_is_active(db_session):
    run = await create_run(db_session, symbol="AAPL", source="manual")
    now = datetime.now(UTC)
    db_session.add(_director_synthesis(run.id, "analyst_dir", now))
    await db_session.commit()

    health = await get_agent_health(db_session, specialist_ids=[], director_ids=["analyst_dir"], as_of=now)

    assert health["analyst_dir"].status == "ACTIVE"


@pytest.mark.asyncio
async def test_director_whose_only_synthesis_is_stale_is_not_connected(db_session):
    run = await create_run(db_session, symbol="AAPL", source="manual")
    now = datetime.now(UTC)
    stale_at = now - HEALTH_FRESHNESS_WINDOW - timedelta(minutes=1)
    db_session.add(_director_synthesis(run.id, "analyst_dir", stale_at))
    await db_session.commit()

    health = await get_agent_health(db_session, specialist_ids=[], director_ids=["analyst_dir"], as_of=now)

    assert health["analyst_dir"].status == "NOT_CONNECTED"
