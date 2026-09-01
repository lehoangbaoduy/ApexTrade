"""OllamaProvider — PRD §11.1/FR-1120. Spec: APEXTR-INFRA-007.

FR-1120: one structured-output repair retry per call, never more. A
transport-level failure (network/HTTP error) is not a structured-output
failure, so it does not consume the repair retry.
"""
from decimal import Decimal

import pytest
from pydantic import BaseModel

from app.agents.providers.ollama_client import GenerateResult
from app.agents.providers.ollama_provider import OllamaProvider


class _Schema(BaseModel):
    agent_id: str
    signal: float


def _patch_generate(monkeypatch, results):
    calls = []

    async def fake_generate(model, system_prompt, prompt):
        calls.append((model, system_prompt, prompt))
        return results[len(calls) - 1]

    monkeypatch.setattr("app.agents.providers.ollama_provider.generate", fake_generate)
    return calls


@pytest.mark.asyncio
async def test_generate_returns_structured_output_on_first_valid_response(monkeypatch):
    calls = _patch_generate(
        monkeypatch,
        [GenerateResult(ok=True, raw_output='{"agent_id": "tech", "signal": 0.5}', tokens_in=10, tokens_out=20, latency_ms=100.0)],
    )

    provider = OllamaProvider()
    result = await provider.generate(
        agent_id="tech", model="qwen3:8b-q4_K_M", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Schema, purpose="specialist_analysis",
    )

    assert len(calls) == 1
    assert result.structured_output == {"agent_id": "tech", "signal": 0.5}
    assert result.tokens_in == 10
    assert result.tokens_out == 20
    assert result.estimated_cost_usd == Decimal("0")
    assert result.provider_request_id is None
    assert result.model == "qwen3:8b-q4_K_M"


@pytest.mark.asyncio
async def test_generate_retries_once_on_invalid_json_then_succeeds(monkeypatch):
    calls = _patch_generate(
        monkeypatch,
        [
            GenerateResult(ok=True, raw_output="not json", tokens_in=10, tokens_out=5, latency_ms=100.0),
            GenerateResult(ok=True, raw_output='{"agent_id": "tech", "signal": 0.5}', tokens_in=12, tokens_out=8, latency_ms=90.0),
        ],
    )

    provider = OllamaProvider()
    result = await provider.generate(
        agent_id="tech", model="qwen3:8b-q4_K_M", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Schema, purpose="specialist_analysis",
    )

    assert len(calls) == 2
    assert result.structured_output == {"agent_id": "tech", "signal": 0.5}
    assert result.tokens_in == 10 + 12
    assert result.tokens_out == 5 + 8
    assert result.latency_ms == pytest.approx(190.0)


@pytest.mark.asyncio
async def test_generate_retries_once_on_schema_violation_then_succeeds(monkeypatch):
    calls = _patch_generate(
        monkeypatch,
        [
            GenerateResult(ok=True, raw_output='{"agent_id": "tech"}', tokens_in=10, tokens_out=5, latency_ms=100.0),
            GenerateResult(ok=True, raw_output='{"agent_id": "tech", "signal": 0.5}', tokens_in=12, tokens_out=8, latency_ms=90.0),
        ],
    )

    provider = OllamaProvider()
    result = await provider.generate(
        agent_id="tech", model="qwen3:8b-q4_K_M", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Schema, purpose="specialist_analysis",
    )

    assert len(calls) == 2
    assert result.structured_output == {"agent_id": "tech", "signal": 0.5}


@pytest.mark.asyncio
async def test_generate_gives_up_after_one_repair_retry_when_still_invalid(monkeypatch):
    calls = _patch_generate(
        monkeypatch,
        [
            GenerateResult(ok=True, raw_output="not json", tokens_in=10, tokens_out=5, latency_ms=100.0),
            GenerateResult(ok=True, raw_output="still not json", tokens_in=11, tokens_out=6, latency_ms=95.0),
        ],
    )

    provider = OllamaProvider()
    result = await provider.generate(
        agent_id="tech", model="qwen3:8b-q4_K_M", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Schema, purpose="specialist_analysis",
    )

    assert len(calls) == 2
    assert result.structured_output is None
    assert result.tokens_in == 10 + 11
    assert result.tokens_out == 5 + 6


@pytest.mark.asyncio
async def test_generate_does_not_spend_the_repair_retry_on_transport_failure(monkeypatch):
    calls = _patch_generate(
        monkeypatch,
        [GenerateResult(ok=False, raw_output=None, tokens_in=None, tokens_out=None, latency_ms=None, degraded_reason="timed out")],
    )

    provider = OllamaProvider()
    result = await provider.generate(
        agent_id="tech", model="qwen3:8b-q4_K_M", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Schema, purpose="specialist_analysis",
    )

    assert len(calls) == 1
    assert result.structured_output is None
    assert result.tokens_in == 0
    assert result.tokens_out == 0


@pytest.mark.asyncio
async def test_first_prompt_states_the_output_schema(monkeypatch):
    """Regression for APEXTR-INFRA-029: confirmed live against the real
    qwen3:8b-q4_K_M model that without the schema stated explicitly, the
    model returns syntactically valid but non-conforming JSON (wrong field
    names/types) every time. The prompt must state every required field name
    from output_schema so the model has an unambiguous contract."""
    calls = _patch_generate(
        monkeypatch,
        [GenerateResult(ok=True, raw_output='{"agent_id": "tech", "signal": 0.5}', tokens_in=10, tokens_out=20, latency_ms=100.0)],
    )

    provider = OllamaProvider()
    await provider.generate(
        agent_id="tech", model="qwen3:8b-q4_K_M", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Schema, purpose="specialist_analysis",
    )

    first_prompt = calls[0][2]
    for field_name in _Schema.model_fields:
        assert field_name in first_prompt


@pytest.mark.asyncio
async def test_repair_prompt_also_states_the_output_schema(monkeypatch):
    """The one allowed FR-1120 repair retry must not repeat the original
    mistake of omitting the schema -- confirmed live that a repair retry
    without the schema fails identically to the first attempt."""
    calls = _patch_generate(
        monkeypatch,
        [
            GenerateResult(ok=True, raw_output="not json", tokens_in=10, tokens_out=5, latency_ms=100.0),
            GenerateResult(ok=True, raw_output='{"agent_id": "tech", "signal": 0.5}', tokens_in=12, tokens_out=8, latency_ms=90.0),
        ],
    )

    provider = OllamaProvider()
    await provider.generate(
        agent_id="tech", model="qwen3:8b-q4_K_M", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Schema, purpose="specialist_analysis",
    )

    repair_prompt = calls[1][2]
    for field_name in _Schema.model_fields:
        assert field_name in repair_prompt


@pytest.mark.asyncio
async def test_second_call_prompt_includes_the_first_attempts_bad_output(monkeypatch):
    calls = _patch_generate(
        monkeypatch,
        [
            GenerateResult(ok=True, raw_output="garbage-output-marker", tokens_in=1, tokens_out=1, latency_ms=1.0),
            GenerateResult(ok=True, raw_output='{"agent_id": "tech", "signal": 0.5}', tokens_in=1, tokens_out=1, latency_ms=1.0),
        ],
    )

    provider = OllamaProvider()
    await provider.generate(
        agent_id="tech", model="qwen3:8b-q4_K_M", system_prompt="sys", context={"symbol": "NVDA"},
        output_schema=_Schema, purpose="specialist_analysis",
    )

    assert "garbage-output-marker" in calls[1][2]
