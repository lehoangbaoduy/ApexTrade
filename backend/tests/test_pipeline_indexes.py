"""Lookup indexes on agent_runs/director_syntheses.

agent_id/director_id indexes: health.py's get_agent_health() filters both
tables by these columns on every call to GET /api/agents/health. Flagged by
staff-engineer code review during Phase 2 M1: without an index this is a
full table scan that gets slower as real pipeline run history accumulates.
Spec: APEXTR-API-001.

run_id indexes: pipeline/service.py's get_run() filters both tables by
run_id on every call to GET /api/pipeline/runs/{run_id} (and after every
create/cancel mutation). Postgres does not auto-index a foreign-key
referencing column, unlike pipeline_stages, which gets one for free from
its UniqueConstraint('run_id', 'stage'). Flagged by staff-engineer code
review during Phase 2 M4 -- same class of defect as APEXTR-API-001, this
time on the two new columns get_run() started querying. Spec:
APEXTR-INFRA-036.

risk_envelopes.symbol index: risk/service.py's get_latest_envelope_for_symbol()
filters by symbol on every GET /api/risk/snapshot and POST /api/reports/risk
call -- same class of defect again. Flagged by staff-engineer code review
during Phase 3 M5. Spec: APEXTR-INFRA-043.
"""
import pytest
from sqlalchemy import text


@pytest.mark.asyncio
async def test_agent_runs_has_an_index_on_agent_id(db_session):
    rows = (await db_session.execute(
        text("SELECT indexdef FROM pg_indexes WHERE tablename = 'agent_runs'")
    )).scalars().all()

    assert any("agent_id" in indexdef for indexdef in rows)


@pytest.mark.asyncio
async def test_director_syntheses_has_an_index_on_director_id(db_session):
    rows = (await db_session.execute(
        text("SELECT indexdef FROM pg_indexes WHERE tablename = 'director_syntheses'")
    )).scalars().all()

    assert any("director_id" in indexdef for indexdef in rows)


@pytest.mark.asyncio
async def test_agent_runs_has_an_index_on_run_id(db_session):
    rows = (await db_session.execute(
        text("SELECT indexdef FROM pg_indexes WHERE tablename = 'agent_runs'")
    )).scalars().all()

    assert any("run_id" in indexdef for indexdef in rows)


@pytest.mark.asyncio
async def test_director_syntheses_has_an_index_on_run_id(db_session):
    rows = (await db_session.execute(
        text("SELECT indexdef FROM pg_indexes WHERE tablename = 'director_syntheses'")
    )).scalars().all()

    assert any("run_id" in indexdef for indexdef in rows)


@pytest.mark.asyncio
async def test_risk_envelopes_has_an_index_on_symbol(db_session):
    rows = (await db_session.execute(
        text("SELECT indexdef FROM pg_indexes WHERE tablename = 'risk_envelopes'")
    )).scalars().all()

    assert any("symbol" in indexdef for indexdef in rows)
