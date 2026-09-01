"""LLMProvider interface — PRD §11.1. Spec: APEXTR-INFRA-007."""
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel


@dataclass(frozen=True)
class LLMResult:
    # None means both the original call and the FR-1120 repair retry failed
    # to produce schema-valid output — the caller decides how to mark a
    # malformed/degraded result; this layer only reports the fact.
    structured_output: dict[str, Any] | None
    tokens_in: int
    tokens_out: int
    cache_tokens: int
    latency_ms: float
    estimated_cost_usd: Decimal
    provider_request_id: str | None
    model: str


@runtime_checkable
class LLMProvider(Protocol):
    async def generate(
        self,
        agent_id: str,
        model: str,
        system_prompt: str,
        context: dict[str, Any],
        output_schema: type[BaseModel],
        purpose: str,
    ) -> LLMResult: ...
