"""LLMProvider interface — PRD §11.1. Spec: APEXTR-INFRA-007."""
import dataclasses
from decimal import Decimal

import pytest

from app.agents.providers.base import LLMProvider, LLMResult


def test_llm_result_holds_all_prd_11_1_fields():
    result = LLMResult(
        structured_output={"signal": 0.5},
        tokens_in=10,
        tokens_out=20,
        cache_tokens=0,
        latency_ms=123.4,
        estimated_cost_usd=Decimal("0"),
        provider_request_id=None,
        model="qwen3:8b-q4_K_M",
    )

    assert result.structured_output == {"signal": 0.5}
    assert result.tokens_in == 10
    assert result.tokens_out == 20
    assert result.cache_tokens == 0
    assert result.latency_ms == 123.4
    assert result.estimated_cost_usd == Decimal("0")
    assert result.provider_request_id is None
    assert result.model == "qwen3:8b-q4_K_M"


def test_llm_result_is_frozen():
    result = LLMResult(
        structured_output=None,
        tokens_in=0,
        tokens_out=0,
        cache_tokens=0,
        latency_ms=0.0,
        estimated_cost_usd=Decimal("0"),
        provider_request_id=None,
        model="m",
    )

    with pytest.raises(dataclasses.FrozenInstanceError):
        result.model = "other"


def test_llm_provider_is_a_runtime_checkable_protocol():
    class FakeProvider:
        async def generate(self, agent_id, model, system_prompt, context, output_schema, purpose):
            raise NotImplementedError

    assert isinstance(FakeProvider(), LLMProvider)


def test_object_missing_generate_is_not_an_llm_provider():
    class NotAProvider:
        pass

    assert not isinstance(NotAProvider(), LLMProvider)
