"""Agent health REST endpoint. Spec: APEXTR-API-001."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.directors.analyst_director import DIRECTOR_ID as ANALYST_DIRECTOR_ID
from app.agents.directors.research_director import DIRECTOR_ID as RESEARCH_DIRECTOR_ID
from app.agents.directors.risk_director import DIRECTOR_ID as RISK_DIRECTOR_ID
from app.agents.health import get_agent_health
from app.agents.specialists.registry import RESEARCH_MODES, RISK_MODES, SPECIALIST_MODES
from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.db.base import get_session
from app.risk.compliance import COMPLIANCE_AGENT_ID

router = APIRouter()

# Every division's specialist/director ids known so far. Phase 3/4 add their
# own ids here as those divisions ship real agents -- get_agent_health needs
# no other change to cover them (APEXTR-API-001's whole point).
# APEXTR-INFRA-042: RISK_MODES/RISK_DIRECTOR_ID/COMPLIANCE_AGENT_ID were
# missing here since Phase 3 M2/M3 shipped them -- compliance.py's own
# docstring already assumed this endpoint carried its health status.
_KNOWN_SPECIALIST_IDS = (
    list(SPECIALIST_MODES.keys()) + list(RESEARCH_MODES.keys())
    + list(RISK_MODES.keys()) + [COMPLIANCE_AGENT_ID]
)
_KNOWN_DIRECTOR_IDS = [ANALYST_DIRECTOR_ID, RESEARCH_DIRECTOR_ID, RISK_DIRECTOR_ID]


class AgentHealthResponse(BaseModel):
    status: str
    last_seen_at: str | None
    last_status: str | None


class AgentHealthMapResponse(BaseModel):
    agents: dict[str, AgentHealthResponse]


@router.get("/api/agents/health", response_model=AgentHealthMapResponse)
async def get_agent_health_route(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> AgentHealthMapResponse:
    health = await get_agent_health(session, specialist_ids=_KNOWN_SPECIALIST_IDS, director_ids=_KNOWN_DIRECTOR_IDS)
    return AgentHealthMapResponse(agents={
        agent_id: AgentHealthResponse(
            status=h.status,
            last_seen_at=h.last_seen_at.isoformat() if h.last_seen_at else None,
            last_status=h.last_status,
        )
        for agent_id, h in health.items()
    })
