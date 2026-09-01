"""Ollama /api/generate client — PRD FR-1110/§11.1. Spec: APEXTR-INFRA-007.

Mirrors app/market/providers/alpaca.py's degraded-result pattern: never
raises on network/HTTP/parse failure, returns a degraded GenerateResult
instead, so a single flaky local-model call can't crash a caller.

Runtime home for this client (moved out of app/agents/benchmark/, which
OllamaProvider must not depend on — benchmark tooling depends on the
runtime client, not the other way around).
"""
from dataclasses import dataclass
from time import monotonic

import httpx

from app.core.settings import get_settings
from app.market.providers._parsing import parse_json_object

# Local generation can take much longer than a typical HTTP call, especially
# on CPU-only hardware.
REQUEST_TIMEOUT_SECONDS = 120.0


@dataclass(frozen=True)
class GenerateResult:
    ok: bool
    raw_output: str | None
    tokens_in: int | None
    tokens_out: int | None
    latency_ms: float | None
    degraded_reason: str | None = None


async def generate(model_tag: str, system_prompt: str, prompt: str) -> GenerateResult:
    settings = get_settings()
    url = f"{settings.ollama_base_url}/api/generate"
    payload = {"model": model_tag, "system": system_prompt, "prompt": prompt, "stream": False}

    started = monotonic()
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            response = await client.post(url, json=payload)
    except httpx.HTTPError as exc:
        return GenerateResult(
            ok=False, raw_output=None, tokens_in=None, tokens_out=None, latency_ms=None,
            degraded_reason=f"Ollama generate request failed: {type(exc).__name__}",
        )
    latency_ms = (monotonic() - started) * 1000

    if response.status_code != 200:
        return GenerateResult(
            ok=False, raw_output=None, tokens_in=None, tokens_out=None, latency_ms=latency_ms,
            degraded_reason=f"Ollama generate returned HTTP {response.status_code}",
        )

    body, parse_error = parse_json_object(response)
    if parse_error:
        return GenerateResult(
            ok=False, raw_output=None, tokens_in=None, tokens_out=None, latency_ms=latency_ms,
            degraded_reason=f"Ollama generate: {parse_error}",
        )

    raw_output = body.get("response")
    if not isinstance(raw_output, str):
        return GenerateResult(
            ok=False, raw_output=None, tokens_in=None, tokens_out=None, latency_ms=latency_ms,
            degraded_reason="Ollama generate response missing 'response' field",
        )

    # prompt_eval_count/eval_count are Ollama's own real token counts for
    # this call (confirmed present on a live non-streaming response this
    # session) — default to 0 rather than None so a caller never has to
    # special-case "the model didn't report it" as a separate null state.
    tokens_in = body.get("prompt_eval_count") or 0
    tokens_out = body.get("eval_count") or 0

    return GenerateResult(ok=True, raw_output=raw_output, tokens_in=tokens_in, tokens_out=tokens_out, latency_ms=latency_ms)
