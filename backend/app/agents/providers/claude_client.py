"""Claude (Anthropic) messages client — PRD §11.1/§15.9. Spec: APEXTR-INFRA-019.

Uses messages.create() with output_config's raw JSON schema, not
messages.parse() — .parse()'s embedded JSON validation raises an uncaught
ValidationError with no access to the response's usage/token data on a
truncated response (verified against the installed SDK's own
lib/_parse/_response.py: parse_text calls TypeAdapter.validate_json with no
try/except), which would make token telemetry unrecoverable on exactly the
failure path FR-1120's retry needs to observe. Parsing happens explicitly in
claude_provider.py instead, mirroring ollama_provider.py's _try_parse.
"""
from dataclasses import dataclass
from time import monotonic
from typing import Any

import anthropic

from app.core.settings import get_settings

REQUEST_TIMEOUT_SECONDS = 60.0
DEFAULT_MAX_TOKENS = 4096


@dataclass(frozen=True)
class GenerateResult:
    ok: bool
    raw_output: str | None
    stop_reason: str | None
    tokens_in: int | None
    tokens_out: int | None
    cache_creation_tokens: int | None
    cache_read_tokens: int | None
    latency_ms: float | None
    request_id: str | None
    degraded_reason: str | None = None


async def generate(
    model: str, system_prompt: str, prompt: str, output_schema_json: dict[str, Any],
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> GenerateResult:
    settings = get_settings()
    if not settings.anthropic_api_key:
        return GenerateResult(
            ok=False, raw_output=None, stop_reason=None, tokens_in=None, tokens_out=None,
            cache_creation_tokens=None, cache_read_tokens=None, latency_ms=None, request_id=None,
            degraded_reason="Anthropic API credentials not configured",
        )

    started = monotonic()
    try:
        async with anthropic.AsyncAnthropic(
            api_key=settings.anthropic_api_key, timeout=REQUEST_TIMEOUT_SECONDS
        ) as client:
            response = await client.messages.create(
                model=model,
                max_tokens=max_tokens,
                system=[{"type": "text", "text": system_prompt, "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": prompt}],
                output_config={"format": {"type": "json_schema", "schema": output_schema_json}},
            )
    except anthropic.AnthropicError as exc:
        # Preserve the real API error (status code + message body) instead of
        # just the exception class name -- confirmed live this was the only
        # thing standing between a genuine 400 (schema validation failure)
        # and an opaque "APIStatusError" that gave no clue what was wrong.
        status_code = getattr(exc, "status_code", None)
        message = getattr(exc, "message", str(exc))
        detail = f"HTTP {status_code}: {message}" if status_code is not None else message
        return GenerateResult(
            ok=False, raw_output=None, stop_reason=None, tokens_in=None, tokens_out=None,
            cache_creation_tokens=None, cache_read_tokens=None, latency_ms=(monotonic() - started) * 1000,
            request_id=None, degraded_reason=f"Anthropic request failed: {type(exc).__name__}: {detail}",
        )
    latency_ms = (monotonic() - started) * 1000

    raw_output = None
    for block in response.content:
        if block.type == "text":
            raw_output = block.text
            break

    usage = response.usage
    return GenerateResult(
        ok=True, raw_output=raw_output, stop_reason=response.stop_reason,
        tokens_in=usage.input_tokens, tokens_out=usage.output_tokens,
        cache_creation_tokens=usage.cache_creation_input_tokens or 0,
        cache_read_tokens=usage.cache_read_input_tokens or 0,
        latency_ms=latency_ms, request_id=response.id,
    )
