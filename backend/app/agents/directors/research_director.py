"""Research Director — PRD §11.8/§12.2, Handoff §11.2. Spec: APEXTR-INFRA-035.

Owns the RESEARCH_DEBATE PipelineStage transition (QUEUED -> RUNNING ->
COMPLETED/FAILED), structurally mirroring the Analyst Director's ownership
of ANALYSIS (see analyst_director.py's module docstring for the shared
agreement_pct/member_contributions design rationale — both use the same
synthesis_helpers now).

Bull/Bear have nothing to argue from except the run's own analyst_dir
DirectorSynthesis (Handoff §11.2), so this stage requires that row to exist
before it can even run run_research_division — a genuinely distinct
precondition from the Analyst Director's, which has no upstream synthesis to
wait on.

Per docs/IMPLEMENTATION_PLAN.md's Phase 1 M8 standing note, this Director's
job is a real adversarial judgment call, not a weighted mean — see
prompts/research_director.py's docstring.
"""
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.directors.analyst_director import DIRECTOR_ID as ANALYST_DIRECTOR_ID
from app.agents.directors.synthesis_helpers import (
    build_member_contributions,
    compute_agreement_pct,
    filter_evidence_ids,
    valid_specialist_runs,
)
from app.agents.prompts import research_director as director_prompt
from app.agents.providers.budget_guard import call_with_budget_guard
from app.agents.providers.claude_provider import ClaudeProvider
from app.agents.schemas import DirectorLLMOutput
from app.agents.specialists.registry import RESEARCH_MODES, compute_research_quorum
from app.agents.specialists.service import run_research_division
from app.core.settings import get_settings
from app.pipeline.models import DirectorSynthesis, PipelineStage
from app.pipeline.service import advance_stage

DIRECTOR_ID = "research_dir"

# Conservative estimates pending real usage data, same rationale as
# analyst_director.py's — a handful of compact specialist_outputs plus the
# system prompt is well under this.
_ESTIMATED_TOKENS_IN = 3000
_ESTIMATED_TOKENS_OUT = 800


@dataclass(frozen=True)
class ResearchStageResult:
    ok: bool
    synthesis: DirectorSynthesis | None
    failure_reason: str | None = None


async def _cutover_stale_not_implemented_stage(session: AsyncSession, run_id: uuid.UUID, stage: str) -> None:
    """One-time self-heal for runs created before APEXTR-INFRA-035 shipped:
    RESEARCH_DEBATE used to seed NOT_IMPLEMENTED, a status with no outgoing
    transition (PIPELINE_STAGE_LIFECYCLE). A run still QUEUED/RUNNING when
    this stage became implemented would otherwise have this stage
    permanently stuck the first time advance_stage tried to move it to
    RUNNING -- silently wasting the ANALYSIS call already billed for that
    run. Only ever promotes NOT_IMPLEMENTED -> QUEUED; a stage that already
    has any other status (including a terminal one from a run that
    genuinely finished under the old two-stage regime) is left untouched --
    rewriting that history would misrepresent what actually happened
    (NFR-0001), not fix a bug."""
    stage_row = (await session.execute(
        select(PipelineStage).where(PipelineStage.run_id == run_id, PipelineStage.stage == stage)
    )).scalar_one_or_none()
    if stage_row is not None and stage_row.status == "NOT_IMPLEMENTED":
        stage_row.status = "QUEUED"
        stage_row.updated_at = datetime.now(UTC)
        await session.commit()


async def run_research_stage(
    session: AsyncSession, run_id: uuid.UUID, symbol: str, user_id: uuid.UUID | None = None
) -> ResearchStageResult:
    await _cutover_stale_not_implemented_stage(session, run_id, "RESEARCH_DEBATE")
    running = await advance_stage(session, run_id, "RESEARCH_DEBATE", "RUNNING")
    if not running.ok:
        return ResearchStageResult(ok=False, synthesis=None, failure_reason=running.reason)

    analyst_synthesis = (await session.execute(
        select(DirectorSynthesis).where(
            DirectorSynthesis.run_id == run_id, DirectorSynthesis.director_id == ANALYST_DIRECTOR_ID
        )
    )).scalar_one_or_none()
    if analyst_synthesis is None:
        reason = "No Analyst Director synthesis found for this run (ANALYSIS stage did not complete)"
        await advance_stage(session, run_id, "RESEARCH_DEBATE", "FAILED", detail=reason)
        return ResearchStageResult(ok=False, synthesis=None, failure_reason=reason)

    agent_runs = await run_research_division(session, run_id, analyst_synthesis)
    quorum = compute_research_quorum(agent_runs)
    if not quorum.met:
        reason = f"Research quorum not met: {quorum.valid_count}/{quorum.required_count} valid specialists"
        await advance_stage(session, run_id, "RESEARCH_DEBATE", "FAILED", detail=reason)
        return ResearchStageResult(ok=False, synthesis=None, failure_reason=reason)

    valid_runs = valid_specialist_runs(agent_runs, RESEARCH_MODES)
    settings = get_settings()
    context = {
        "run_id": str(run_id), "symbol": symbol,
        "specialist_outputs": {r.agent_id: r.output for r in valid_runs},
    }

    try:
        guarded = await call_with_budget_guard(
            session, ClaudeProvider(), agent_id=DIRECTOR_ID, model=settings.director_model,
            system_prompt=director_prompt.SYSTEM_PROMPT, context=context,
            output_schema=DirectorLLMOutput, purpose="research_director_synthesis",
            estimated_tokens_in=_ESTIMATED_TOKENS_IN, estimated_tokens_out=_ESTIMATED_TOKENS_OUT,
            user_id=user_id,
        )
    except Exception as exc:  # noqa: BLE001 — the real call may already be billed; the stage must not strand in RUNNING
        reason = f"Research Director LLM call raised unexpectedly: {type(exc).__name__}: {exc}"
        await advance_stage(session, run_id, "RESEARCH_DEBATE", "FAILED", detail=reason)
        return ResearchStageResult(ok=False, synthesis=None, failure_reason=reason)

    if not guarded.ok or guarded.result is None or guarded.result.structured_output is None:
        reason = f"Research Director LLM call failed: {guarded.reason or 'no structured output after repair retry'}"
        await advance_stage(session, run_id, "RESEARCH_DEBATE", "FAILED", detail=reason)
        return ResearchStageResult(ok=False, synthesis=None, failure_reason=reason)

    llm_output = guarded.result.structured_output
    member_contributions = build_member_contributions(agent_runs, valid_runs)
    agreement_pct = compute_agreement_pct(valid_runs)
    key_evidence_ids = filter_evidence_ids(llm_output.get("key_evidence_ids", []), valid_runs)

    now = datetime.now(UTC)
    synthesis = DirectorSynthesis(
        id=uuid.uuid4(), run_id=run_id, director_id=DIRECTOR_ID,
        stance=llm_output["stance"], confidence=llm_output["confidence"],
        agreement_pct=agreement_pct, member_contributions=member_contributions,
        key_evidence_ids=key_evidence_ids, key_conflicts=llm_output.get("key_conflicts", []),
        summary=llm_output["summary"], created_at=now, updated_at=now,
    )
    try:
        session.add(synthesis)
        await session.commit()
        await session.refresh(synthesis)
    except Exception as exc:  # noqa: BLE001 — the real call already succeeded and was billed; the stage must not strand in RUNNING
        await session.rollback()
        reason = f"Failed to persist research director synthesis: {type(exc).__name__}: {exc}"
        await advance_stage(session, run_id, "RESEARCH_DEBATE", "FAILED", detail=reason)
        return ResearchStageResult(ok=False, synthesis=None, failure_reason=reason)

    await advance_stage(session, run_id, "RESEARCH_DEBATE", "COMPLETED", payload_ref=synthesis.id)
    return ResearchStageResult(ok=True, synthesis=synthesis)
