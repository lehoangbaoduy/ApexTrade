"""Budget-gated LLM call wrapper — proves the cost-ledger reserve/call/
record/release plumbing against a real priced model. Spec: APEXTR-INFRA-008.

Not used by OllamaProvider — PRD §15.8 keeps local inference outside the
$10 Anthropic cap, so only a real-spend provider is expected to route
through this wrapper.
"""
import uuid
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.providers.base import LLMProvider, LLMResult
from app.cost.pricing import StalePricingError, UnknownModelError
from app.cost.service import record_actual, release_reservation, reserve_spend


@dataclass(frozen=True)
class GuardedGenerateResult:
    ok: bool
    result: LLMResult | None
    reason: str | None = None


async def call_with_budget_guard(
    session: AsyncSession,
    provider: LLMProvider,
    *,
    agent_id: str,
    model: str,
    system_prompt: str,
    context: dict[str, Any],
    output_schema: type[BaseModel],
    purpose: str,
    estimated_tokens_in: int,
    estimated_tokens_out: int,
    user_id: uuid.UUID | None = None,
) -> GuardedGenerateResult:
    try:
        reservation = await reserve_spend(
            session, purpose, model, estimated_tokens_in, estimated_tokens_out, user_id=user_id
        )
    except (UnknownModelError, StalePricingError) as exc:
        return GuardedGenerateResult(ok=False, result=None, reason=str(exc))

    if not reservation.ok:
        return GuardedGenerateResult(ok=False, result=None, reason=reservation.reason)

    try:
        result = await provider.generate(
            agent_id=agent_id, model=model, system_prompt=system_prompt,
            context=context, output_schema=output_schema, purpose=purpose,
        )
    except Exception as exc:  # noqa: BLE001 — any provider failure must release, not leave a stale reservation
        await release_reservation(session, reservation.spend.id)
        return GuardedGenerateResult(ok=False, result=None, reason=f"provider call failed: {type(exc).__name__}: {exc}")

    try:
        await record_actual(session, reservation.spend.id, result.tokens_in, result.tokens_out, result.cache_tokens)
    except Exception as exc:  # noqa: BLE001 — the real call already succeeded and was billed; must not escape uncaught
        # A failed commit inside record_actual leaves the session's pending
        # mutations (e.g. row.status already set to "completed" in memory)
        # stale relative to the DB, and requires an explicit rollback before
        # the caller can safely use the session again — e.g. the Analyst
        # Director's next call, advance_stage(FAILED), does its own
        # select+commit right after this returns.
        await session.rollback()
        return GuardedGenerateResult(ok=False, result=None, reason=f"failed to record actual spend: {type(exc).__name__}: {exc}")

    return GuardedGenerateResult(ok=True, result=result, reason=None)
