"""OllamaProvider — PRD §11.1/FR-1120. Spec: APEXTR-INFRA-007.

FR-1120: one structured-output repair retry per call, never more. A
transport-level failure does not consume the repair retry — that retry
exists to let the model fix its own invalid output, which is meaningless
when the model was never reached.

Never touches app/cost/service.py's reservation ledger: Ollama is local
inference, explicitly outside the $10 Anthropic cap per PRD §15.8.
"""
import json
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ValidationError

from app.agents.providers.base import LLMResult
from app.agents.providers.ollama_client import generate

# A real prompt-engineering pass over AgentContext lands in M5 — this is a
# scaffold that renders context honestly (no fabricated framing) to prove
# the provider/retry/cost-guard plumbing first.
_CONTEXT_INSTRUCTION = "Analyze the following context and respond only with JSON matching the required schema."


def _render_prompt(context: dict[str, Any], output_schema: type[BaseModel]) -> str:
    # APEXTR-INFRA-029: confirmed live that without the schema stated
    # explicitly, qwen3:8b-q4_K_M returns syntactically valid but
    # non-conforming JSON (invented field names/types) every time -- "JSON
    # matching the required schema" alone gives the model nothing concrete
    # to match against.
    schema_json = json.dumps(output_schema.model_json_schema())
    return (
        f"{_CONTEXT_INSTRUCTION}\n\n"
        f"Required JSON schema:\n{schema_json}\n\n"
        f"Context:\n{json.dumps(context, default=str)}"
    )


def _render_repair_prompt(original_prompt: str, bad_output: str | None, error: str) -> str:
    # Repeats the schema (already embedded in original_prompt by
    # _render_prompt) rather than trusting the model to recall it from the
    # first attempt -- confirmed live that a repair retry without a restated
    # schema fails identically to the original attempt.
    return (
        f"{original_prompt}\n\n"
        f"Your previous response was invalid: {bad_output!r}\n"
        f"Validation error: {error}\n"
        "Respond again with ONLY valid JSON matching the required schema stated above."
    )


def _try_parse(raw_output: str | None, output_schema: type[BaseModel]) -> tuple[dict[str, Any] | None, str]:
    if raw_output is None:
        return None, "no output"
    try:
        parsed = output_schema.model_validate_json(raw_output)
    except (ValidationError, ValueError) as exc:
        return None, str(exc)
    return parsed.model_dump(), ""


class OllamaProvider:
    async def generate(
        self,
        agent_id: str,
        model: str,
        system_prompt: str,
        context: dict[str, Any],
        output_schema: type[BaseModel],
        purpose: str,
    ) -> LLMResult:
        prompt = _render_prompt(context, output_schema)
        result = await generate(model, system_prompt, prompt)

        if not result.ok:
            return LLMResult(
                structured_output=None, tokens_in=0, tokens_out=0, cache_tokens=0,
                latency_ms=result.latency_ms or 0.0, estimated_cost_usd=Decimal("0"),
                provider_request_id=None, model=model,
            )

        tokens_in = result.tokens_in or 0
        tokens_out = result.tokens_out or 0
        latency_ms = result.latency_ms or 0.0

        structured_output, error = _try_parse(result.raw_output, output_schema)
        if structured_output is not None:
            return LLMResult(
                structured_output=structured_output, tokens_in=tokens_in, tokens_out=tokens_out, cache_tokens=0,
                latency_ms=latency_ms, estimated_cost_usd=Decimal("0"), provider_request_id=None, model=model,
            )

        # FR-1120: exactly one repair retry, never more.
        repair_prompt = _render_repair_prompt(prompt, result.raw_output, error)
        retry_result = await generate(model, system_prompt, repair_prompt)
        tokens_in += retry_result.tokens_in or 0
        tokens_out += retry_result.tokens_out or 0
        latency_ms += retry_result.latency_ms or 0.0

        if retry_result.ok:
            structured_output, _ = _try_parse(retry_result.raw_output, output_schema)

        return LLMResult(
            structured_output=structured_output, tokens_in=tokens_in, tokens_out=tokens_out, cache_tokens=0,
            latency_ms=latency_ms, estimated_cost_usd=Decimal("0"), provider_request_id=None, model=model,
        )
