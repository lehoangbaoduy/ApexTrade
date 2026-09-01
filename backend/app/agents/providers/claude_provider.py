"""ClaudeProvider — PRD §11.1/FR-1120/§15.9. Spec: APEXTR-INFRA-019.

FR-1120: one structured-output repair retry per call, never more.
- A transport-level failure does not consume the repair retry — same
  precedent as OllamaProvider (the model was never reached).
- stop_reason == "refusal" does not consume the repair retry either —
  retrying an identical refused request is pointless spend.
- A truncated response (stop_reason == "max_tokens") needs no special
  case: it naturally fails to parse, which is the same condition that
  triggers a retry for plain malformed JSON.
"""
import json
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ValidationError

from app.agents.providers.base import LLMResult
from app.agents.providers.claude_client import generate
from app.cost.pricing import StalePricingError, UnknownModelError, estimate_cost_usd

_CONTEXT_INSTRUCTION = "Analyze the following context and respond only with JSON matching the required schema."


def _render_prompt(context: dict[str, Any]) -> str:
    return f"{_CONTEXT_INSTRUCTION}\n\n{json.dumps(context, default=str)}"


# APEXTR-INFRA-031: confirmed live, immediately after APEXTR-INFRA-030
# landed, that Anthropic's strict structured-output mode also rejects
# JSON-Schema *validation* keywords -- "For 'integer' type, properties
# maximum, minimum are not supported" -- from exactly the kind of
# Field(ge=..., le=...) bound DirectorLLMOutput.confidence/
# CIOLLMOutput.confidence both use. Confirmed live that stripping this full
# set (Anthropic's json_schema format only supports structural keywords:
# type/properties/required/enum/items/$ref/$defs/additionalProperties) lets
# both real schemas succeed end-to-end.
_UNSUPPORTED_SCHEMA_KEYWORDS = frozenset({
    "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf",
    "minLength", "maxLength", "pattern", "minItems", "maxItems", "uniqueItems", "format",
})


def _sanitize_for_claude(schema: dict[str, Any]) -> dict[str, Any]:
    """Makes a Pydantic model_json_schema() output acceptable to Anthropic's
    strict structured-output mode: strips unsupported validation keywords
    (APEXTR-INFRA-031) and sets additionalProperties:false on every
    object-typed node that doesn't already declare it (APEXTR-INFRA-030).
    Walks the whole schema tree so this stays correct regardless of nesting
    depth. Never overwrites an existing additionalProperties value -- a
    dict[str, T] field legitimately sets it to a value-type schema (an open
    map), and overwriting that to False would silently break the field
    instead of hardening it."""
    def _walk(node: Any) -> Any:
        if isinstance(node, dict):
            walked = {
                key: _walk(value) for key, value in node.items() if key not in _UNSUPPORTED_SCHEMA_KEYWORDS
            }
            if walked.get("type") == "object" and "additionalProperties" not in walked:
                walked["additionalProperties"] = False
            return walked
        if isinstance(node, list):
            return [_walk(item) for item in node]
        return node

    return _walk(schema)


def _render_repair_prompt(original_prompt: str, bad_output: str | None, error: str) -> str:
    return (
        f"{original_prompt}\n\n"
        f"Your previous response was invalid: {bad_output!r}\n"
        f"Validation error: {error}\n"
        "Respond again with ONLY valid JSON matching the required schema."
    )


def _estimate_cost_or_zero(model: str, tokens_in: int, tokens_out: int) -> Decimal:
    # Security-review regression: this runs AFTER the real API call already
    # succeeded and spent real tokens. estimated_cost_usd is purely
    # informational (never read by the cost ledger — record_actual
    # recomputes actual_cost_usd independently), so it must never be allowed
    # to raise generate() into budget_guard's catch-all, which would release
    # the reservation as if the call never happened and silently lose the
    # real spend/output.
    try:
        return estimate_cost_usd(model, tokens_in, tokens_out)
    except (StalePricingError, UnknownModelError):
        return Decimal("0")


def _try_parse(raw_output: str | None, output_schema: type[BaseModel]) -> tuple[dict[str, Any] | None, str]:
    if raw_output is None:
        return None, "no output"
    try:
        parsed = output_schema.model_validate_json(raw_output)
    except (ValidationError, ValueError) as exc:
        return None, str(exc)
    return parsed.model_dump(), ""


class ClaudeProvider:
    async def generate(
        self,
        agent_id: str,
        model: str,
        system_prompt: str,
        context: dict[str, Any],
        output_schema: type[BaseModel],
        purpose: str,
    ) -> LLMResult:
        prompt = _render_prompt(context)
        schema_json = _sanitize_for_claude(output_schema.model_json_schema())
        result = await generate(model, system_prompt, prompt, schema_json)

        if not result.ok:
            return LLMResult(
                structured_output=None, tokens_in=0, tokens_out=0, cache_tokens=0,
                latency_ms=result.latency_ms or 0.0, estimated_cost_usd=Decimal("0"),
                provider_request_id=None, model=model,
            )

        tokens_in = result.tokens_in or 0
        tokens_out = result.tokens_out or 0
        cache_tokens = (result.cache_creation_tokens or 0) + (result.cache_read_tokens or 0)
        latency_ms = result.latency_ms or 0.0
        request_id = result.request_id

        if result.stop_reason == "refusal":
            return LLMResult(
                structured_output=None, tokens_in=tokens_in, tokens_out=tokens_out, cache_tokens=cache_tokens,
                latency_ms=latency_ms, estimated_cost_usd=_estimate_cost_or_zero(model, tokens_in, tokens_out),
                provider_request_id=request_id, model=model,
            )

        structured_output, error = _try_parse(result.raw_output, output_schema)
        if structured_output is not None:
            return LLMResult(
                structured_output=structured_output, tokens_in=tokens_in, tokens_out=tokens_out,
                cache_tokens=cache_tokens, latency_ms=latency_ms,
                estimated_cost_usd=_estimate_cost_or_zero(model, tokens_in, tokens_out),
                provider_request_id=request_id, model=model,
            )

        # FR-1120: exactly one repair retry, never more.
        repair_prompt = _render_repair_prompt(prompt, result.raw_output, error)
        retry_result = await generate(model, system_prompt, repair_prompt, schema_json)
        tokens_in += retry_result.tokens_in or 0
        tokens_out += retry_result.tokens_out or 0
        cache_tokens += (retry_result.cache_creation_tokens or 0) + (retry_result.cache_read_tokens or 0)
        latency_ms += retry_result.latency_ms or 0.0

        if retry_result.ok:
            request_id = retry_result.request_id
            structured_output, _ = _try_parse(retry_result.raw_output, output_schema)

        return LLMResult(
            structured_output=structured_output, tokens_in=tokens_in, tokens_out=tokens_out,
            cache_tokens=cache_tokens, latency_ms=latency_ms,
            estimated_cost_usd=_estimate_cost_or_zero(model, tokens_in, tokens_out),
            provider_request_id=request_id, model=model,
        )
