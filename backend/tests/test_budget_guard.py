"""Budget-gated LLM call wrapper — proves the cost-ledger reserve/call/
record/release plumbing against a real priced model. Spec: APEXTR-INFRA-008.

Not exercised by OllamaProvider — PRD §15.8 keeps local inference outside
the $10 Anthropic cap, so only a real-spend provider (e.g. a future
ClaudeProvider) is expected to route through this wrapper.
"""
from decimal import Decimal

import pytest
from pydantic import BaseModel
from sqlalchemy import select

from app.agents.providers.base import LLMResult
from app.agents.providers.budget_guard import call_with_budget_guard
from app.cost.models import LlmSpend
from app.cost.service import reserve_spend


class _Schema(BaseModel):
    x: int


class _FakeProvider:
    def __init__(self, result=None, exc=None):
        self._result = result
        self._exc = exc
        self.calls = 0

    async def generate(self, agent_id, model, system_prompt, context, output_schema, purpose):
        self.calls += 1
        if self._exc is not None:
            raise self._exc
        return self._result


@pytest.mark.asyncio
async def test_guard_reserves_calls_provider_once_and_records_actual_tokens(db_session):
    fake_result = LLMResult(
        structured_output={"x": 1}, tokens_in=500, tokens_out=800, cache_tokens=0,
        latency_ms=42.0, estimated_cost_usd=Decimal("0"), provider_request_id="req-1", model="claude-haiku-4-5",
    )
    provider = _FakeProvider(result=fake_result)

    guarded = await call_with_budget_guard(
        db_session, provider, agent_id="analyst_director", model="claude-haiku-4-5",
        system_prompt="sys", context={}, output_schema=_Schema, purpose="director_synthesis",
        estimated_tokens_in=1000, estimated_tokens_out=1000,
    )

    assert guarded.ok is True
    assert guarded.result is fake_result
    assert provider.calls == 1

    row = (await db_session.execute(select(LlmSpend))).scalars().one()
    assert row.status == "completed"
    assert row.tokens_in == 500
    assert row.tokens_out == 800


@pytest.mark.asyncio
async def test_guard_never_calls_provider_when_cap_would_be_exceeded(db_session):
    # 2,000,000 in + 266,667 out at claude-sonnet-5 rates ($3.00/$15.00 per
    # MTok) quantizes to exactly the $10.00 default cap.
    await reserve_spend(
        db_session, purpose="copilot", model="claude-sonnet-5", estimated_tokens_in=2_000_000, estimated_tokens_out=266_667
    )
    provider = _FakeProvider(result=None)

    guarded = await call_with_budget_guard(
        db_session, provider, agent_id="analyst_director", model="claude-haiku-4-5",
        system_prompt="sys", context={}, output_schema=_Schema, purpose="director_synthesis",
        estimated_tokens_in=1000, estimated_tokens_out=1000,
    )

    assert guarded.ok is False
    assert guarded.reason is not None
    assert provider.calls == 0


@pytest.mark.asyncio
async def test_guard_releases_reservation_when_provider_raises(db_session):
    provider = _FakeProvider(exc=RuntimeError("model call failed"))

    guarded = await call_with_budget_guard(
        db_session, provider, agent_id="analyst_director", model="claude-haiku-4-5",
        system_prompt="sys", context={}, output_schema=_Schema, purpose="director_synthesis",
        estimated_tokens_in=1000, estimated_tokens_out=1000,
    )

    assert guarded.ok is False
    row = (await db_session.execute(select(LlmSpend))).scalars().one()
    assert row.status == "released"


@pytest.mark.asyncio
async def test_guard_returns_ok_false_without_raising_on_unknown_model(db_session):
    provider = _FakeProvider(result=None)

    guarded = await call_with_budget_guard(
        db_session, provider, agent_id="analyst_director", model="totally-unknown-model",
        system_prompt="sys", context={}, output_schema=_Schema, purpose="director_synthesis",
        estimated_tokens_in=1000, estimated_tokens_out=1000,
    )

    assert guarded.ok is False
    assert guarded.reason is not None
    assert provider.calls == 0


@pytest.mark.asyncio
async def test_guard_returns_ok_false_without_raising_on_stale_pricing(db_session, monkeypatch):
    from app.cost.pricing import StalePricingError

    async def fake_reserve_spend(*args, **kwargs):
        raise StalePricingError("price expired")

    monkeypatch.setattr("app.agents.providers.budget_guard.reserve_spend", fake_reserve_spend)
    provider = _FakeProvider(result=None)

    guarded = await call_with_budget_guard(
        db_session, provider, agent_id="analyst_director", model="claude-sonnet-5",
        system_prompt="sys", context={}, output_schema=_Schema, purpose="director_synthesis",
        estimated_tokens_in=1000, estimated_tokens_out=1000,
    )

    assert guarded.ok is False
    assert provider.calls == 0


@pytest.mark.asyncio
async def test_guard_returns_ok_false_without_raising_when_record_actual_raises_unexpectedly(db_session, monkeypatch):
    # Security-review finding (APEXTR-INFRA-021): record_actual() sits
    # outside this function's try/except for provider.generate() failures —
    # the real call already succeeded and was billed by this point, so an
    # unexpected exception from record_actual (a genuine DB failure, not
    # just a pricing lookup — that narrower case is fixed separately in
    # record_actual itself) must not escape this guarded boundary raw and
    # strand the caller with no path to a clean failure result.
    #
    # This drives a REAL commit failure inside record_actual's own
    # session.commit() (not a monkeypatched record_actual itself) so the
    # test actually exercises session-poisoning risk: catching the
    # exception without a rollback would leave the session unusable for
    # whatever the caller does next (e.g. the Analyst Director's subsequent
    # advance_stage(FAILED) call), silently reintroducing the exact
    # "uncaught exception strands the caller" bug this fix exists to close.
    fake_result = LLMResult(
        structured_output={"x": 1}, tokens_in=500, tokens_out=800, cache_tokens=0,
        latency_ms=42.0, estimated_cost_usd=Decimal("0"), provider_request_id="req-1", model="claude-haiku-4-5",
    )
    provider = _FakeProvider(result=fake_result)

    original_commit = db_session.commit
    call_count = {"n": 0}

    async def flaky_commit():
        call_count["n"] += 1
        if call_count["n"] == 3:
            raise RuntimeError("simulated DB failure recording actual spend")
        return await original_commit()

    monkeypatch.setattr(db_session, "commit", flaky_commit)

    guarded = await call_with_budget_guard(
        db_session, provider, agent_id="analyst_director", model="claude-haiku-4-5",
        system_prompt="sys", context={}, output_schema=_Schema, purpose="director_synthesis",
        estimated_tokens_in=1000, estimated_tokens_out=1000,
    )

    assert guarded.ok is False
    assert guarded.reason is not None
    assert provider.calls == 1

    # The session must remain usable after the caught exception, and the
    # reservation's earlier, genuinely-committed "reserved" row must survive
    # the rollback — only the failed record_actual mutation is undone.
    rows = (await db_session.execute(select(LlmSpend))).scalars().all()
    assert len(rows) == 1
    assert rows[0].status == "reserved"
