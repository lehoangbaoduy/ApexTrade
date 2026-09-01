"""Deterministic Compliance check — PRD §17.6. Spec: APEXTR-INFRA-039.

Not an LLM call — PRD §11.8: "Risk veto/Compliance result is separate
authority and cannot be diluted by weight." A hard-rule failure here forces
the Risk Director's envelope to VETO unconditionally, overriding whatever
risk_dir's own LLM judgment would have said, and trips the circuit breaker.

Phase 3 scope (docs/IMPLEMENTATION_PLAN.md's Phase 3 M1 entry has the full
rationale): most of §17.6's hard-rule list needs real trade legs or a real
portfolio, both Phase 4. What's genuinely checkable now:
- the circuit breaker isn't already HALTED (§17.6's "circuit-breaker
  enforcement", §17.7's own enforcement rule)
- Risk's own specialist quorum is met (§17.6's "required quorum")
- market data for the symbol is currently fresh (§17.6's "stale/invalid
  critical data blocks new exposure") — reuses the exact same real gate
  the on-demand request path already uses, rather than inventing a second
  freshness check
- paper_trading_only is true (§17.6's "paper-only")

A rule FAILURE is a normal, correctly-computed outcome, not an agent
malfunction — the produced AgentRun.status is always COMPLETED (the check
itself always ran successfully); the verdict (passed/rules) lives in
output, exactly the same status/decision split CIO's own decision=NO_TRADE
already uses without failing the CIO_REVIEW stage.
"""
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.specialists.registry import QuorumResult
from app.config_.service import get_or_create_org_config
from app.pipeline.models import AgentRun
from app.pipeline.ondemand_gate import check_data_freshness
from app.risk.circuit_breaker import BreakerStatus

COMPLIANCE_AGENT_ID = "compliance"


@dataclass(frozen=True)
class ComplianceResult:
    passed: bool
    rules: list[dict]


async def run_compliance_check(
    session: AsyncSession,
    run_id: uuid.UUID,
    symbol: str,
    breaker_status: BreakerStatus,
    quorum: QuorumResult,
) -> tuple[ComplianceResult, AgentRun]:
    rules: list[dict] = []

    breaker_ok = breaker_status.status != "HALTED"
    rules.append({
        "rule": "circuit_breaker_not_halted", "passed": breaker_ok,
        "detail": breaker_status.reason if not breaker_ok else None,
    })

    rules.append({
        "rule": "required_quorum", "passed": quorum.met,
        "detail": f"{quorum.valid_count}/{quorum.required_count} valid specialists" if not quorum.met else None,
    })

    freshness = await check_data_freshness(symbol)
    rules.append({"rule": "data_freshness", "passed": freshness.ok, "detail": freshness.reason})

    org_config = await get_or_create_org_config(session)
    rules.append({
        "rule": "paper_trading_only", "passed": org_config.paper_trading_only,
        "detail": None if org_config.paper_trading_only else "organization is not configured for paper-trading-only",
    })

    passed = all(rule["passed"] for rule in rules)
    now = datetime.now(UTC)
    agent_run = AgentRun(
        id=uuid.uuid4(), run_id=run_id, agent_id=COMPLIANCE_AGENT_ID, status="COMPLETED",
        output={"passed": passed, "rules": rules},
        created_at=now, updated_at=now,
    )
    return ComplianceResult(passed=passed, rules=rules), agent_run
