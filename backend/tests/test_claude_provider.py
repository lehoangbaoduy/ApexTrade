"""ClaudeProvider — PRD §11.1/FR-1120/§15.9. Spec: APEXTR-INFRA-019.

FR-1120: one structured-output repair retry per call, never more.
- A transport-level failure does not consume the repair retry (same
  precedent as OllamaProvider — the model was never reached).
- stop_reason == "refusal" does not consume the repair retry either —
  retrying an identical refused request is pointless spend.
- A truncated response (stop_reason == "max_tokens") needs no special case:
  it naturally fails to parse, which is the same condition that triggers a
  retry for plain malformed JSON.
"""
from decimal import Decimal

import pytest
from pydantic import BaseModel

from app.agents.providers.claude_client import GenerateResult
from app.agents.providers.claude_provider import ClaudeProvider
from app.cost.pricing import StalePricingError, estimate_cost_usd


class _Schema(BaseModel):
    agent_id: str
    signal: float


def _patch_generate(monkeypatch, results):
    calls = []

    async def fake_generate(model, system_prompt, prompt, output_schema_json, **kwargs):
        calls.append((model, system_prompt, prompt, output_schema_json))
        return results[len(calls) - 1]

    monkeypatch.setattr("app.agents.providers.claude_provider.generate", fake_generate)
    return calls


@pytest.mark.asyncio
async def test_generate_returns_structured_output_on_first_valid_response(monkeypatch):
    calls = _patch_generate(
        monkeypatch,
        [GenerateResult(
            ok=True, raw_output='{"agent_id": "analyst_dir", "signal": 0.5}', stop_reason="end_turn",
            tokens_in=120, tokens_out=45, cache_creation_tokens=30, cache_read_tokens=10,
            latency_ms=200.0, request_id="msg_1",
        )],
    )

    provider = ClaudeProvider()
    result = await provider.generate(
        agent_id="analyst_dir", model="claude-sonnet-5", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Schema, purpose="director_synthesis",
    )

    assert len(calls) == 1
    assert result.structured_output == {"agent_id": "analyst_dir", "signal": 0.5}
    assert result.tokens_in == 120
    assert result.tokens_out == 45
    assert result.cache_tokens == 40
    assert result.provider_request_id == "msg_1"
    assert result.model == "claude-sonnet-5"
    assert result.estimated_cost_usd == estimate_cost_usd("claude-sonnet-5", 120, 45)


@pytest.mark.asyncio
async def test_generate_retries_once_on_invalid_json_then_succeeds(monkeypatch):
    calls = _patch_generate(
        monkeypatch,
        [
            GenerateResult(ok=True, raw_output="not json", stop_reason="end_turn", tokens_in=100, tokens_out=10,
                            cache_creation_tokens=0, cache_read_tokens=0, latency_ms=150.0, request_id="msg_1"),
            GenerateResult(ok=True, raw_output='{"agent_id": "analyst_dir", "signal": 0.5}', stop_reason="end_turn",
                            tokens_in=110, tokens_out=15, cache_creation_tokens=0, cache_read_tokens=0,
                            latency_ms=140.0, request_id="msg_2"),
        ],
    )

    provider = ClaudeProvider()
    result = await provider.generate(
        agent_id="analyst_dir", model="claude-sonnet-5", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Schema, purpose="director_synthesis",
    )

    assert len(calls) == 2
    assert result.structured_output == {"agent_id": "analyst_dir", "signal": 0.5}
    assert result.tokens_in == 100 + 110
    assert result.tokens_out == 10 + 15
    assert result.provider_request_id == "msg_2"


@pytest.mark.asyncio
async def test_generate_retries_once_on_schema_violation_then_succeeds(monkeypatch):
    _patch_generate(
        monkeypatch,
        [
            GenerateResult(ok=True, raw_output='{"agent_id": "analyst_dir"}', stop_reason="end_turn",
                            tokens_in=100, tokens_out=10, cache_creation_tokens=0, cache_read_tokens=0,
                            latency_ms=150.0, request_id="msg_1"),
            GenerateResult(ok=True, raw_output='{"agent_id": "analyst_dir", "signal": 0.5}', stop_reason="end_turn",
                            tokens_in=110, tokens_out=15, cache_creation_tokens=0, cache_read_tokens=0,
                            latency_ms=140.0, request_id="msg_2"),
        ],
    )

    provider = ClaudeProvider()
    result = await provider.generate(
        agent_id="analyst_dir", model="claude-sonnet-5", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Schema, purpose="director_synthesis",
    )

    assert result.structured_output == {"agent_id": "analyst_dir", "signal": 0.5}


@pytest.mark.asyncio
async def test_generate_retries_once_on_truncated_response_then_succeeds(monkeypatch):
    # stop_reason == "max_tokens" needs no special-case branch — the
    # truncated JSON simply fails to parse, which already triggers the one
    # allowed repair retry via the same path as plain malformed JSON.
    calls = _patch_generate(
        monkeypatch,
        [
            GenerateResult(ok=True, raw_output='{"agent_id": "analyst_d', stop_reason="max_tokens",
                            tokens_in=100, tokens_out=4096, cache_creation_tokens=0, cache_read_tokens=0,
                            latency_ms=500.0, request_id="msg_1"),
            GenerateResult(ok=True, raw_output='{"agent_id": "analyst_dir", "signal": 0.5}', stop_reason="end_turn",
                            tokens_in=110, tokens_out=15, cache_creation_tokens=0, cache_read_tokens=0,
                            latency_ms=140.0, request_id="msg_2"),
        ],
    )

    provider = ClaudeProvider()
    result = await provider.generate(
        agent_id="analyst_dir", model="claude-sonnet-5", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Schema, purpose="director_synthesis",
    )

    assert len(calls) == 2
    assert result.structured_output == {"agent_id": "analyst_dir", "signal": 0.5}


@pytest.mark.asyncio
async def test_generate_gives_up_after_one_repair_retry_when_still_invalid(monkeypatch):
    calls = _patch_generate(
        monkeypatch,
        [
            GenerateResult(ok=True, raw_output="not json", stop_reason="end_turn", tokens_in=100, tokens_out=10,
                            cache_creation_tokens=0, cache_read_tokens=0, latency_ms=150.0, request_id="msg_1"),
            GenerateResult(ok=True, raw_output="still not json", stop_reason="end_turn", tokens_in=105, tokens_out=12,
                            cache_creation_tokens=0, cache_read_tokens=0, latency_ms=145.0, request_id="msg_2"),
        ],
    )

    provider = ClaudeProvider()
    result = await provider.generate(
        agent_id="analyst_dir", model="claude-sonnet-5", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Schema, purpose="director_synthesis",
    )

    assert len(calls) == 2
    assert result.structured_output is None
    assert result.tokens_in == 100 + 105
    assert result.tokens_out == 10 + 12


@pytest.mark.asyncio
async def test_generate_does_not_spend_the_repair_retry_on_transport_failure(monkeypatch):
    calls = _patch_generate(
        monkeypatch,
        [GenerateResult(ok=False, raw_output=None, stop_reason=None, tokens_in=None, tokens_out=None,
                         cache_creation_tokens=None, cache_read_tokens=None, latency_ms=None,
                         request_id=None, degraded_reason="Anthropic request failed: APIConnectionError")],
    )

    provider = ClaudeProvider()
    result = await provider.generate(
        agent_id="analyst_dir", model="claude-sonnet-5", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Schema, purpose="director_synthesis",
    )

    assert len(calls) == 1
    assert result.structured_output is None
    assert result.tokens_in == 0
    assert result.tokens_out == 0


@pytest.mark.asyncio
async def test_generate_does_not_spend_the_repair_retry_on_refusal(monkeypatch):
    calls = _patch_generate(
        monkeypatch,
        [GenerateResult(ok=True, raw_output=None, stop_reason="refusal", tokens_in=50, tokens_out=0,
                         cache_creation_tokens=0, cache_read_tokens=0, latency_ms=80.0, request_id="msg_1")],
    )

    provider = ClaudeProvider()
    result = await provider.generate(
        agent_id="analyst_dir", model="claude-sonnet-5", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Schema, purpose="director_synthesis",
    )

    assert len(calls) == 1
    assert result.structured_output is None
    assert result.tokens_in == 50
    assert result.tokens_out == 0


@pytest.mark.asyncio
async def test_second_call_prompt_includes_the_first_attempts_bad_output(monkeypatch):
    calls = _patch_generate(
        monkeypatch,
        [
            GenerateResult(ok=True, raw_output="garbage-output-marker", stop_reason="end_turn", tokens_in=1,
                            tokens_out=1, cache_creation_tokens=0, cache_read_tokens=0, latency_ms=1.0, request_id="msg_1"),
            GenerateResult(ok=True, raw_output='{"agent_id": "analyst_dir", "signal": 0.5}', stop_reason="end_turn",
                            tokens_in=1, tokens_out=1, cache_creation_tokens=0, cache_read_tokens=0,
                            latency_ms=1.0, request_id="msg_2"),
        ],
    )

    provider = ClaudeProvider()
    await provider.generate(
        agent_id="analyst_dir", model="claude-sonnet-5", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Schema, purpose="director_synthesis",
    )

    assert "garbage-output-marker" in calls[1][2]


@pytest.mark.asyncio
async def test_generate_passes_the_output_schema_with_additional_properties_false(monkeypatch):
    """Regression for APEXTR-INFRA-030: confirmed live against the real
    Anthropic API that a raw Pydantic model_json_schema() (which omits
    additionalProperties) gets HTTP 400 -- 'additionalProperties must be
    explicitly set to false'. The schema sent to Claude must have it set."""
    calls = _patch_generate(
        monkeypatch,
        [GenerateResult(ok=True, raw_output='{"agent_id": "analyst_dir", "signal": 0.5}', stop_reason="end_turn",
                         tokens_in=1, tokens_out=1, cache_creation_tokens=0, cache_read_tokens=0,
                         latency_ms=1.0, request_id="msg_1")],
    )

    provider = ClaudeProvider()
    await provider.generate(
        agent_id="analyst_dir", model="claude-sonnet-5", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Schema, purpose="director_synthesis",
    )

    sent_schema = calls[0][3]
    assert sent_schema["additionalProperties"] is False
    # _Schema is flat (no $defs) -- every other property must survive
    # untouched. Schemas with $defs are covered by the nested-defs tests below.
    for key, value in _Schema.model_json_schema().items():
        assert sent_schema[key] == value


@pytest.mark.asyncio
async def test_generate_sets_additional_properties_false_on_nested_defs_too(monkeypatch):
    """Phase 1's schemas (DirectorLLMOutput/CIOLLMOutput) are flat today, but
    this must not silently stop working once a nested BaseModel field shows
    up in $defs -- Anthropic's additionalProperties requirement applies to
    every object-typed schema node, not just the top level."""

    class _Nested(BaseModel):
        label: str

    class _SchemaWithNesting(BaseModel):
        agent_id: str
        nested: _Nested

    calls = _patch_generate(
        monkeypatch,
        [GenerateResult(ok=True, raw_output='{"agent_id": "x", "nested": {"label": "y"}}', stop_reason="end_turn",
                         tokens_in=1, tokens_out=1, cache_creation_tokens=0, cache_read_tokens=0,
                         latency_ms=1.0, request_id="msg_1")],
    )

    provider = ClaudeProvider()
    await provider.generate(
        agent_id="analyst_dir", model="claude-sonnet-5", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_SchemaWithNesting, purpose="director_synthesis",
    )

    sent_schema = calls[0][3]
    assert sent_schema["additionalProperties"] is False
    assert "_Nested" in sent_schema["$defs"]
    for defn in sent_schema["$defs"].values():
        if defn.get("type") == "object":
            assert defn["additionalProperties"] is False


@pytest.mark.asyncio
async def test_additional_properties_false_reaches_doubly_nested_defs(monkeypatch):
    """Code-review finding on APEXTR-INFRA-030: a one-level-deep walk over
    $defs misses an object nested inside another $defs entry (BaseModel
    containing a BaseModel field). Must be set at every depth, not just the
    top level and its immediate $defs."""

    class _Inner(BaseModel):
        value: str

    class _Middle(BaseModel):
        inner: _Inner

    class _Outer(BaseModel):
        agent_id: str
        middle: _Middle

    calls = _patch_generate(
        monkeypatch,
        [GenerateResult(ok=True, raw_output='{"agent_id": "x", "middle": {"inner": {"value": "y"}}}',
                         stop_reason="end_turn", tokens_in=1, tokens_out=1, cache_creation_tokens=0,
                         cache_read_tokens=0, latency_ms=1.0, request_id="msg_1")],
    )

    provider = ClaudeProvider()
    await provider.generate(
        agent_id="analyst_dir", model="claude-sonnet-5", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Outer, purpose="director_synthesis",
    )

    sent_schema = calls[0][3]
    assert sent_schema["additionalProperties"] is False
    object_defs = [defn for defn in sent_schema["$defs"].values() if defn.get("type") == "object"]
    assert len(object_defs) == 2  # _Inner and _Middle both land in $defs
    for defn in object_defs:
        assert defn["additionalProperties"] is False


@pytest.mark.asyncio
async def test_strips_unsupported_validation_keywords_from_the_schema(monkeypatch):
    """Regression for APEXTR-INFRA-031: confirmed live, immediately after
    APEXTR-INFRA-030 landed, that Anthropic's real strict structured-output
    mode ALSO rejects numeric/string validation keywords -- "For 'integer'
    type, properties maximum, minimum are not supported" -- from exactly the
    kind of Field(ge=..., le=...) bound DirectorLLMOutput.confidence and
    CIOLLMOutput.confidence both use. Confirmed live that stripping the full
    keyword set below (in addition to additionalProperties:false) lets both
    real schemas succeed end-to-end."""
    from pydantic import Field

    class _Bounded(BaseModel):
        confidence: int = Field(ge=0, le=100)
        code: str = Field(min_length=1, max_length=10, pattern=r"^[A-Z]+$")
        tags: list[str] = Field(min_length=1, max_length=4)

    calls = _patch_generate(
        monkeypatch,
        [GenerateResult(ok=True, raw_output='{"confidence": 50, "code": "AB", "tags": ["x"]}', stop_reason="end_turn",
                         tokens_in=1, tokens_out=1, cache_creation_tokens=0, cache_read_tokens=0,
                         latency_ms=1.0, request_id="msg_1")],
    )

    provider = ClaudeProvider()
    await provider.generate(
        agent_id="analyst_dir", model="claude-sonnet-5", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Bounded, purpose="director_synthesis",
    )

    sent_schema = calls[0][3]
    unsupported_keys = {
        "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf",
        "minLength", "maxLength", "pattern", "minItems", "maxItems", "uniqueItems", "format",
    }

    def _assert_clean(node):
        if isinstance(node, dict):
            assert unsupported_keys.isdisjoint(node.keys())
            for value in node.values():
                _assert_clean(value)
        elif isinstance(node, list):
            for item in node:
                _assert_clean(item)

    _assert_clean(sent_schema)
    # additionalProperties:false must still be set (APEXTR-INFRA-030's fix
    # must keep working alongside this one).
    assert sent_schema["additionalProperties"] is False


@pytest.mark.asyncio
async def test_additional_properties_false_does_not_override_a_real_dict_value_schema(monkeypatch):
    """A dict[str, T] field legitimately sets additionalProperties to a
    value-type schema (Pydantic's normal representation of an open map).
    Forcibly overwriting that to False would silently break the field
    (Anthropic would then reject any actual key the model tries to emit) --
    only an object node with NO additionalProperties at all should get one
    added."""

    class _WithMap(BaseModel):
        agent_id: str
        metadata: dict[str, str]

    calls = _patch_generate(
        monkeypatch,
        [GenerateResult(ok=True, raw_output='{"agent_id": "x", "metadata": {"k": "v"}}', stop_reason="end_turn",
                         tokens_in=1, tokens_out=1, cache_creation_tokens=0, cache_read_tokens=0,
                         latency_ms=1.0, request_id="msg_1")],
    )

    provider = ClaudeProvider()
    await provider.generate(
        agent_id="analyst_dir", model="claude-sonnet-5", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_WithMap, purpose="director_synthesis",
    )

    sent_schema = calls[0][3]
    assert sent_schema["additionalProperties"] is False
    assert sent_schema["properties"]["metadata"]["additionalProperties"] == {"type": "string"}


@pytest.mark.asyncio
async def test_generate_still_returns_real_tokens_and_output_when_cost_estimation_is_stale(monkeypatch):
    # Security-review regression: estimate_cost_usd() runs AFTER the real API
    # call already succeeded and spent real tokens. If it were allowed to
    # raise, generate() would raise too, budget_guard's catch-all would
    # release the reservation as if the call never happened, and the real
    # spend/output would be silently lost — even though estimated_cost_usd
    # is purely informational (never read by the ledger; record_actual
    # recomputes actual_cost_usd independently). generate() must never raise
    # on a pricing-lookup failure; it must degrade estimated_cost_usd to $0
    # while preserving the real tokens/structured_output.
    _patch_generate(
        monkeypatch,
        [GenerateResult(
            ok=True, raw_output='{"agent_id": "analyst_dir", "signal": 0.5}', stop_reason="end_turn",
            tokens_in=120, tokens_out=45, cache_creation_tokens=30, cache_read_tokens=10,
            latency_ms=200.0, request_id="msg_1",
        )],
    )

    def fake_estimate_cost_usd(model, tokens_in, tokens_out):
        raise StalePricingError(f"price for '{model}' expired")

    monkeypatch.setattr("app.agents.providers.claude_provider.estimate_cost_usd", fake_estimate_cost_usd)

    provider = ClaudeProvider()
    result = await provider.generate(
        agent_id="analyst_dir", model="claude-sonnet-5", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Schema, purpose="director_synthesis",
    )

    assert result.structured_output == {"agent_id": "analyst_dir", "signal": 0.5}
    assert result.tokens_in == 120
    assert result.tokens_out == 45
    assert result.estimated_cost_usd == Decimal("0")
