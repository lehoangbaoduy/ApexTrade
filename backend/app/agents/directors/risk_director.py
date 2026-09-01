"""Risk Director — PRD §11.8/§12.3/§17. Spec: APEXTR-INFRA-039.

Owns the RISK_APPROVAL PipelineStage transition, structurally mirroring
Research Director's ownership of RESEARCH_DEBATE (see research_director.py's
module docstring for the shared shape rationale — both use the same
synthesis_helpers, both require the prior stage's synthesis to exist first).

Per PRD §17.2, Risk evaluates the research thesis and proposed exposure
intent before exact trade legs exist — requires research_dir's synthesis to
exist first, exactly like Research required analyst_dir's.

The circuit breaker HALT check happens FIRST, before running any specialist
or Compliance work — if already HALTED, this short-circuits straight to a
persisted VETO envelope at zero additional LLM/Ollama cost. PRD §17.7:
HALTED "allows analysis/monitoring" — ANALYSIS/RESEARCH_DEBATE already ran
normally before this stage even starts.

Compliance is a separate, deterministic authority (PRD §11.8: "cannot be
diluted by weight") — a Compliance FAIL forces status=VETO unconditionally,
overriding whatever the LLM's own judgment would have said, and trips the
breaker. An LLM-judged VETO (Compliance passed, the model itself chose
VETO) does NOT trip the breaker: PRD §17.7 explicitly says low CIO
conviction is not a circuit-breaker trigger, and the same principle applies
here — a single-run qualitative Risk judgment call is a legitimate per-run
NO_TRADE outcome, not a fund-wide halt condition. Only a genuine
deterministic Compliance breach halts the whole fund.

dis_before/var_before_pct_nav are real as of Phase 4 M2 (APEXTR-INFRA-047)
— computed from the real M1 ledger via the shared portfolio_snapshot module
at every envelope-persisting site, including the HALT/Compliance-FAIL VETO
paths (real book state doesn't depend on why the run stopped, and this
snapshot costs Alpaca calls, not LLM calls, so the HALT path's "zero
additional LLM cost" guarantee holds). dis_min_after/var_max_after_pct_nav
stay null until Phase 4 M3 supplies a real TradeCandidate to project
post-construction impact against — see risk/models.py's docstring.
"""
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.directors.research_director import DIRECTOR_ID as RESEARCH_DIRECTOR_ID
from app.agents.directors.synthesis_helpers import (
    build_member_contributions,
    compute_agreement_pct,
    filter_evidence_ids,
    valid_specialist_runs,
)
from app.agents.prompts import risk_director as director_prompt
from app.agents.providers.budget_guard import call_with_budget_guard
from app.agents.providers.claude_provider import ClaudeProvider
from app.agents.schemas import RiskDirectorLLMOutput
from app.agents.specialists.registry import RISK_MODES, compute_risk_quorum
from app.agents.specialists.service import run_risk_division
from app.core.settings import get_settings
from app.pipeline.models import DirectorSynthesis, PipelineStage
from app.pipeline.service import advance_stage
from app.risk.circuit_breaker import get_breaker_status
from app.risk.circuit_breaker import trigger as trigger_breaker
from app.risk.compliance import run_compliance_check
from app.risk.models import RiskEnvelope
from app.risk.portfolio_snapshot import get_portfolio_dis_snapshot
from app.risk.var import compute_var_95

DIRECTOR_ID = "risk_dir"

# Conservative estimates pending real usage data, same rationale as
# analyst_director.py's/research_director.py's.
_ESTIMATED_TOKENS_IN = 3200
_ESTIMATED_TOKENS_OUT = 800


async def _compute_dis_var_before(session: AsyncSession) -> tuple[float | None, float | None, list[str]]:
    """Real portfolio-level DIS/VaR as of right now — PRD §17.4/§17.5, real
    since Phase 4 M1's ledger + M2's dis.py/var.py (APEXTR-INFRA-047). The
    returned risk_flags entries are only ever an honest degraded-data
    signal (a held position's real price is unobtainable, or correlation
    history is still insufficient) — never a substitute for a real number."""
    snapshot = await get_portfolio_dis_snapshot(session)
    if snapshot is None:
        return None, None, ["portfolio_risk_data_unavailable: a held position's real price data could not be retrieved"]

    var_result = compute_var_95(
        exposures=snapshot["exposures"], returns_by_symbol=snapshot["returns_by_symbol"], nav=snapshot["nav"],
    )

    flags = []
    if snapshot["status"] == "INCOMPLETE":
        flags.append(f"dis_incomplete: {snapshot['reason']}")
    if var_result["status"] == "INCOMPLETE":
        flags.append(f"var_incomplete: {var_result['reason']}")

    return snapshot["dis"], var_result["var_pct_nav"], flags


@dataclass(frozen=True)
class RiskStageResult:
    ok: bool
    synthesis: DirectorSynthesis | None
    envelope: RiskEnvelope | None
    failure_reason: str | None = None


async def _cutover_stale_not_implemented_stage(session: AsyncSession, run_id: uuid.UUID, stage: str) -> None:
    """Same one-time self-heal research_director.py's own cutover performs
    for RESEARCH_DEBATE — a run created before this milestone shipped would
    otherwise have RISK_APPROVAL permanently stuck NOT_IMPLEMENTED (no
    outgoing transition in PIPELINE_STAGE_LIFECYCLE), silently wasting the
    already-billed ANALYSIS/RESEARCH_DEBATE calls for that run."""
    stage_row = (await session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run_id, PipelineStage.stage == stage)
    )).scalar_one_or_none()
    if stage_row is not None and stage_row.status == "NOT_IMPLEMENTED":
        stage_row.status = "QUEUED"
        stage_row.updated_at = datetime.now(UTC)
        await session.commit()


async def _persist_veto(
    session: AsyncSession, run_id: uuid.UUID, symbol: str, summary: str, risk_flags: list[str],
    dis_before: float | None, var_before_pct_nav: float | None,
) -> tuple[RiskEnvelope, DirectorSynthesis]:
    now = datetime.now(UTC)
    envelope = RiskEnvelope(
        id=uuid.uuid4(), run_id=run_id, symbol=symbol, status="VETO",
        max_position_pct_nav=None, max_loss_pct_nav=None, max_contracts=None,
        allowed_strategy_classes=[], prohibited_actions=["all exposure-increasing actions"],
        required_exit_conditions=[], risk_flags=risk_flags,
        dis_before=dis_before, dis_min_after=None, var_before_pct_nav=var_before_pct_nav, var_max_after_pct_nav=None,
        created_at=now, updated_at=now,
    )
    synthesis = DirectorSynthesis(
        id=uuid.uuid4(), run_id=run_id, director_id=DIRECTOR_ID,
        stance="VETO", confidence=100, agreement_pct=0, member_contributions=[],
        key_evidence_ids=[], key_conflicts=[], summary=summary,
        created_at=now, updated_at=now,
    )
    session.add(envelope)
    session.add(synthesis)
    await session.commit()
    await session.refresh(envelope)
    await session.refresh(synthesis)
    return envelope, synthesis


async def run_risk_stage(
    session: AsyncSession, run_id: uuid.UUID, symbol: str, user_id: uuid.UUID | None = None
) -> RiskStageResult:
    await _cutover_stale_not_implemented_stage(session, run_id, "RISK_APPROVAL")
    running = await advance_stage(session, run_id, "RISK_APPROVAL", "RUNNING")
    if not running.ok:
        return RiskStageResult(ok=False, synthesis=None, envelope=None, failure_reason=running.reason)

    research_synthesis = (await session.execute(
        select(DirectorSynthesis).where(
            DirectorSynthesis.run_id == run_id, DirectorSynthesis.director_id == RESEARCH_DIRECTOR_ID
        )
    )).scalar_one_or_none()
    if research_synthesis is None:
        reason = "No Research Director synthesis found for this run (RESEARCH_DEBATE stage did not complete)"
        await advance_stage(session, run_id, "RISK_APPROVAL", "FAILED", detail=reason)
        return RiskStageResult(ok=False, synthesis=None, envelope=None, failure_reason=reason)

    breaker_status = await get_breaker_status(session)
    if breaker_status.status == "HALTED":
        dis_before, var_before_pct_nav, extra_flags = await _compute_dis_var_before(session)
        summary = (
            f"Circuit breaker is HALTED ({breaker_status.reason}); no new exposure-increasing "
            "risk approval is possible until a human clears it."
        )
        envelope, synthesis = await _persist_veto(
            session, run_id, symbol, summary=summary,
            risk_flags=[f"circuit_breaker_halted: {breaker_status.reason}", *extra_flags],
            dis_before=dis_before, var_before_pct_nav=var_before_pct_nav,
        )
        await advance_stage(session, run_id, "RISK_APPROVAL", "COMPLETED", payload_ref=envelope.id)
        return RiskStageResult(ok=True, synthesis=synthesis, envelope=envelope)

    agent_runs = await run_risk_division(session, run_id, symbol)
    quorum = compute_risk_quorum(agent_runs)

    compliance_result, compliance_run = await run_compliance_check(session, run_id, symbol, breaker_status, quorum)
    session.add(compliance_run)
    await session.commit()

    if not quorum.met:
        reason = f"Risk quorum not met: {quorum.valid_count}/{quorum.required_count} valid specialists"
        await advance_stage(session, run_id, "RISK_APPROVAL", "FAILED", detail=reason)
        return RiskStageResult(ok=False, synthesis=None, envelope=None, failure_reason=reason)

    if not compliance_result.passed:
        dis_before, var_before_pct_nav, extra_flags = await _compute_dis_var_before(session)
        failed_rules = [rule["rule"] for rule in compliance_result.rules if not rule["passed"]]
        summary = f"Compliance hard-rule failure: {', '.join(failed_rules)}"
        envelope, synthesis = await _persist_veto(
            session, run_id, symbol, summary=summary,
            risk_flags=[f"compliance_failed:{rule}" for rule in failed_rules] + extra_flags,
            dis_before=dis_before, var_before_pct_nav=var_before_pct_nav,
        )
        try:
            await trigger_breaker(session, reason=summary, run_id=run_id)
        except Exception as exc:  # noqa: BLE001 — a Compliance FAIL is a real fund-wide halt condition; if the trip itself can't be recorded, that must surface as a loud FAILED stage, never a silent COMPLETED that leaves the fund reporting ACTIVE despite an on-record breach
            reason = f"Compliance FAIL persisted as VETO but circuit breaker trigger failed: {type(exc).__name__}: {exc}"
            await advance_stage(session, run_id, "RISK_APPROVAL", "FAILED", detail=reason)
            return RiskStageResult(ok=False, synthesis=synthesis, envelope=envelope, failure_reason=reason)
        await advance_stage(session, run_id, "RISK_APPROVAL", "COMPLETED", payload_ref=envelope.id)
        return RiskStageResult(ok=True, synthesis=synthesis, envelope=envelope)

    valid_runs = valid_specialist_runs(agent_runs, RISK_MODES)
    settings = get_settings()
    context = {
        "run_id": str(run_id), "symbol": symbol,
        "research_synthesis": {
            "stance": research_synthesis.stance, "confidence": research_synthesis.confidence,
            "summary": research_synthesis.summary, "key_conflicts": research_synthesis.key_conflicts,
        },
        "specialist_outputs": {r.agent_id: r.output for r in valid_runs},
    }

    try:
        guarded = await call_with_budget_guard(
            session, ClaudeProvider(), agent_id=DIRECTOR_ID, model=settings.director_model,
            system_prompt=director_prompt.SYSTEM_PROMPT, context=context,
            output_schema=RiskDirectorLLMOutput, purpose="risk_director_envelope",
            estimated_tokens_in=_ESTIMATED_TOKENS_IN, estimated_tokens_out=_ESTIMATED_TOKENS_OUT,
            user_id=user_id,
        )
    except Exception as exc:  # noqa: BLE001 — the real call may already be billed; the stage must not strand in RUNNING
        reason = f"Risk Director LLM call raised unexpectedly: {type(exc).__name__}: {exc}"
        await advance_stage(session, run_id, "RISK_APPROVAL", "FAILED", detail=reason)
        return RiskStageResult(ok=False, synthesis=None, envelope=None, failure_reason=reason)

    if not guarded.ok or guarded.result is None or guarded.result.structured_output is None:
        reason = f"Risk Director LLM call failed: {guarded.reason or 'no structured output after repair retry'}"
        await advance_stage(session, run_id, "RISK_APPROVAL", "FAILED", detail=reason)
        return RiskStageResult(ok=False, synthesis=None, envelope=None, failure_reason=reason)

    llm_output = guarded.result.structured_output
    member_contributions = build_member_contributions(agent_runs, valid_runs)
    agreement_pct = compute_agreement_pct(valid_runs)
    key_evidence_ids = filter_evidence_ids(llm_output.get("key_evidence_ids", []), valid_runs)
    dis_before, var_before_pct_nav, extra_flags = await _compute_dis_var_before(session)

    now = datetime.now(UTC)
    envelope = RiskEnvelope(
        id=uuid.uuid4(), run_id=run_id, symbol=symbol, status=llm_output["status"],
        max_position_pct_nav=llm_output.get("max_position_pct_nav"),
        max_loss_pct_nav=llm_output.get("max_loss_pct_nav"),
        max_contracts=llm_output.get("max_contracts"),
        allowed_strategy_classes=llm_output.get("allowed_strategy_classes", []),
        prohibited_actions=llm_output.get("prohibited_actions", []),
        required_exit_conditions=llm_output.get("required_exit_conditions", []),
        risk_flags=[*llm_output.get("risk_flags", []), *extra_flags],
        dis_before=dis_before, dis_min_after=None, var_before_pct_nav=var_before_pct_nav, var_max_after_pct_nav=None,
        created_at=now, updated_at=now,
    )
    synthesis = DirectorSynthesis(
        id=uuid.uuid4(), run_id=run_id, director_id=DIRECTOR_ID,
        stance=llm_output["status"], confidence=llm_output["confidence"],
        agreement_pct=agreement_pct, member_contributions=member_contributions,
        key_evidence_ids=key_evidence_ids, key_conflicts=llm_output.get("key_conflicts", []),
        summary=llm_output["summary"], created_at=now, updated_at=now,
    )
    try:
        session.add(envelope)
        session.add(synthesis)
        await session.commit()
        await session.refresh(envelope)
        await session.refresh(synthesis)
    except Exception as exc:  # noqa: BLE001 — the real call already succeeded and was billed; the stage must not strand in RUNNING
        await session.rollback()
        reason = f"Failed to persist risk envelope: {type(exc).__name__}: {exc}"
        await advance_stage(session, run_id, "RISK_APPROVAL", "FAILED", detail=reason)
        return RiskStageResult(ok=False, synthesis=None, envelope=None, failure_reason=reason)

    # An LLM-judged VETO (as opposed to a Compliance FAIL, already handled
    # above) does NOT trip the breaker — see module docstring.
    await advance_stage(session, run_id, "RISK_APPROVAL", "COMPLETED", payload_ref=envelope.id)
    return RiskStageResult(ok=True, synthesis=synthesis, envelope=envelope)
