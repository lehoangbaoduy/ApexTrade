"""Analyst Director — PRD §11.8/§12.2. Spec: APEXTR-INFRA-020.

Owns the ANALYSIS PipelineStage transition (QUEUED -> RUNNING -> COMPLETED/
FAILED) — per specialists/service.py's own docstring, wiring that transition
was left to this module. run_analyst_division only produces AgentRun rows;
it never touches pipeline_stages.

agreement_pct is the pool-internal plurality share among valid (Active +
COMPLETED) specialists' ratings, computed BEFORE the Director LLM call.
Tying it to the LLM's own chosen stance instead would be circular — a 1/1/1
split reads the same agreement_pct no matter which stance the LLM picks, and
a contrarian stance would misleadingly read as "0% agreement" rather than
showing up as low confidence + key_conflicts, where it belongs.

member_contributions uses equal-weight normalization among valid specialists
(no server-side per-agent blend-weight config exists — the frontend's
Settings blend-weight panel is the only place per-agent weights live today).
Largest-remainder rounding lands the weights on exactly 100. Every division
member appears in the trace, including PAUSED/FAILED/NOT_IMPLEMENTED rows at
weight_pct=0, per PRD §11.8's "shadow/malformed/failed outputs receive 0" —
the trace is a full accounting, not a list of only the successes.
"""
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.directors.synthesis_helpers import (
    build_member_contributions as _build_member_contributions,
    compute_agreement_pct as _compute_agreement_pct,
    filter_evidence_ids as _filter_evidence_ids,
    valid_specialist_runs as _valid_specialist_runs_generic,
)
from app.agents.prompts import analyst_director as director_prompt
from app.agents.providers.budget_guard import call_with_budget_guard
from app.agents.providers.claude_provider import ClaudeProvider
from app.agents.schemas import DirectorLLMOutput
from app.agents.specialists.registry import SPECIALIST_MODES, compute_analyst_quorum
from app.agents.specialists.service import run_analyst_division
from app.core.settings import get_settings
from app.pipeline.models import AgentRun, DirectorSynthesis
from app.pipeline.service import advance_stage

DIRECTOR_ID = "analyst_dir"

# Conservative estimates pending real usage data (revisited in M9's cost
# governance verification once real Director calls have run) — a handful of
# compact specialist_outputs plus the system prompt is well under this.
_ESTIMATED_TOKENS_IN = 3000
_ESTIMATED_TOKENS_OUT = 800


@dataclass(frozen=True)
class AnalysisStageResult:
    ok: bool
    synthesis: DirectorSynthesis | None
    failure_reason: str | None = None


def _valid_specialist_runs(agent_runs: list[AgentRun]) -> list[AgentRun]:
    return _valid_specialist_runs_generic(agent_runs, SPECIALIST_MODES)


async def run_analysis_stage(
    session: AsyncSession, run_id: uuid.UUID, symbol: str, user_id: uuid.UUID | None = None
) -> AnalysisStageResult:
    running = await advance_stage(session, run_id, "ANALYSIS", "RUNNING")
    if not running.ok:
        return AnalysisStageResult(ok=False, synthesis=None, failure_reason=running.reason)

    agent_runs = await run_analyst_division(session, run_id, symbol)
    quorum = compute_analyst_quorum(agent_runs)
    if not quorum.met:
        reason = f"Analyst quorum not met: {quorum.valid_count}/{quorum.required_count} valid specialists"
        await advance_stage(session, run_id, "ANALYSIS", "FAILED", detail=reason)
        return AnalysisStageResult(ok=False, synthesis=None, failure_reason=reason)

    valid_runs = _valid_specialist_runs(agent_runs)
    settings = get_settings()
    context = {
        "run_id": str(run_id), "symbol": symbol,
        "specialist_outputs": {r.agent_id: r.output for r in valid_runs},
    }

    try:
        guarded = await call_with_budget_guard(
            session, ClaudeProvider(), agent_id=DIRECTOR_ID, model=settings.director_model,
            system_prompt=director_prompt.SYSTEM_PROMPT, context=context,
            output_schema=DirectorLLMOutput, purpose="analyst_director_synthesis",
            estimated_tokens_in=_ESTIMATED_TOKENS_IN, estimated_tokens_out=_ESTIMATED_TOKENS_OUT,
            user_id=user_id,
        )
    except Exception as exc:  # noqa: BLE001 — the real call may already be billed; the stage must not strand in RUNNING
        reason = f"Director LLM call raised unexpectedly: {type(exc).__name__}: {exc}"
        await advance_stage(session, run_id, "ANALYSIS", "FAILED", detail=reason)
        return AnalysisStageResult(ok=False, synthesis=None, failure_reason=reason)

    if not guarded.ok or guarded.result is None or guarded.result.structured_output is None:
        reason = f"Director LLM call failed: {guarded.reason or 'no structured output after repair retry'}"
        await advance_stage(session, run_id, "ANALYSIS", "FAILED", detail=reason)
        return AnalysisStageResult(ok=False, synthesis=None, failure_reason=reason)

    llm_output = guarded.result.structured_output
    member_contributions = _build_member_contributions(agent_runs, valid_runs)
    agreement_pct = _compute_agreement_pct(valid_runs)
    key_evidence_ids = _filter_evidence_ids(llm_output.get("key_evidence_ids", []), valid_runs)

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
        reason = f"Failed to persist director synthesis: {type(exc).__name__}: {exc}"
        await advance_stage(session, run_id, "ANALYSIS", "FAILED", detail=reason)
        return AnalysisStageResult(ok=False, synthesis=None, failure_reason=reason)

    await advance_stage(session, run_id, "ANALYSIS", "COMPLETED", payload_ref=synthesis.id)
    return AnalysisStageResult(ok=True, synthesis=synthesis)
