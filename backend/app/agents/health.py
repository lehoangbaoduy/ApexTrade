"""Real per-agent health status. Spec: APEXTR-API-001.

Derived entirely from existing AgentRun/DirectorSynthesis rows -- no new
heartbeat/polling mechanism, no new columns. Generic across every division:
callers pass whatever agent_ids/director_ids currently exist (Analyst's
today, Research's once M2/M3 land, Risk's/Trading's automatically once
their own agents produce a first real row in Phase 3/4) and get back real
status for each -- an agent with no real history correctly stays
NOT_CONNECTED rather than fabricating a status for it (NFR-0001).

Directors have no queryable "the LLM call failed" row (run_analysis_stage
only ever persists a DirectorSynthesis after a successful call), so
DEGRADED is a specialist-only distinction here -- inventing a DEGRADED
signal for Directors from data that doesn't exist would itself be the kind
of fabrication this feature exists to avoid.
"""
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.pipeline.models import AgentRun, DirectorSynthesis

HEALTH_FRESHNESS_WINDOW = timedelta(hours=24)


@dataclass(frozen=True)
class AgentHealth:
    status: str  # "ACTIVE" | "DEGRADED" | "NOT_CONNECTED"
    last_seen_at: datetime | None
    last_status: str | None


def _most_recent_by_key(rows: list, key: str) -> dict[str, object]:
    latest: dict[str, object] = {}
    for row in rows:
        agent_key = getattr(row, key)
        current = latest.get(agent_key)
        if current is None or row.created_at > current.created_at:
            latest[agent_key] = row
    return latest


async def get_agent_health(
    session: AsyncSession,
    specialist_ids: list[str],
    director_ids: list[str],
    as_of: datetime | None = None,
) -> dict[str, AgentHealth]:
    as_of = as_of or datetime.now(UTC)
    cutoff = as_of - HEALTH_FRESHNESS_WINDOW
    health: dict[str, AgentHealth] = {}

    if specialist_ids:
        runs = (await session.execute(
            select(AgentRun).where(AgentRun.agent_id.in_(specialist_ids))
        )).scalars().all()
        latest_by_agent = _most_recent_by_key(runs, "agent_id")
        for agent_id in specialist_ids:
            run = latest_by_agent.get(agent_id)
            if run is None or run.created_at < cutoff:
                health[agent_id] = AgentHealth(status="NOT_CONNECTED", last_seen_at=None, last_status=None)
            elif run.status == "COMPLETED":
                health[agent_id] = AgentHealth(status="ACTIVE", last_seen_at=run.created_at, last_status=run.status)
            elif run.status == "NOT_IMPLEMENTED":
                # A PAUSED specialist (e.g. flow) genuinely gets a
                # NOT_IMPLEMENTED row every run by design (honest-accounting
                # precedent in specialists/service.py) -- that is not a
                # malfunction, so it must never read as DEGRADED.
                health[agent_id] = AgentHealth(status="NOT_CONNECTED", last_seen_at=None, last_status=None)
            else:
                health[agent_id] = AgentHealth(status="DEGRADED", last_seen_at=run.created_at, last_status=run.status)

    if director_ids:
        syntheses = (await session.execute(
            select(DirectorSynthesis).where(DirectorSynthesis.director_id.in_(director_ids))
        )).scalars().all()
        latest_by_director = _most_recent_by_key(syntheses, "director_id")
        for director_id in director_ids:
            synthesis = latest_by_director.get(director_id)
            if synthesis is None or synthesis.created_at < cutoff:
                health[director_id] = AgentHealth(status="NOT_CONNECTED", last_seen_at=None, last_status=None)
            else:
                health[director_id] = AgentHealth(status="ACTIVE", last_seen_at=synthesis.created_at, last_status="COMPLETED")

    return health
