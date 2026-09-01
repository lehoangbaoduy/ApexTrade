"""Risk REST query helpers — Engineering Handoff §6.8. Spec: APEXTR-INFRA-043.

Both helpers order by (created_at desc, id desc) rather than created_at
alone -- two rows can share a created_at timestamp (same-millisecond
writes), and ORDER BY on a tied column alone is undefined order in
Postgres. Mirrors circuit_breaker.py's get_breaker_status precedent
exactly (that tie-break was a real code-review finding there).
"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.pipeline.models import AgentRun, PipelineRun
from app.risk.compliance import COMPLIANCE_AGENT_ID
from app.risk.models import RiskEnvelope


async def get_latest_envelope_for_symbol(session: AsyncSession, symbol: str) -> RiskEnvelope | None:
    return (await session.execute(
        select(RiskEnvelope)
        .where(RiskEnvelope.symbol == symbol)
        .order_by(RiskEnvelope.created_at.desc(), RiskEnvelope.id.desc())
        .limit(1)
    )).scalar_one_or_none()


async def get_latest_compliance_run_for_symbol(session: AsyncSession, symbol: str) -> AgentRun | None:
    # AgentRun has no symbol column -- join to PipelineRun, which does.
    return (await session.execute(
        select(AgentRun)
        .join(PipelineRun, PipelineRun.id == AgentRun.run_id)
        .where(PipelineRun.symbol == symbol, AgentRun.agent_id == COMPLIANCE_AGENT_ID)
        .order_by(AgentRun.created_at.desc(), AgentRun.id.desc())
        .limit(1)
    )).scalar_one_or_none()
