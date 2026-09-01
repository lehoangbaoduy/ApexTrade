"""Claude (Anthropic) messages client — PRD §11.1/§15.9. Spec: APEXTR-INFRA-019.

Uses messages.create() with output_config's raw JSON schema, not
messages.parse() — .parse()'s embedded JSON validation raises an uncaught
ValidationError with no access to the response's usage/token data on a
truncated response (verified against the installed SDK's own
lib/_parse/_response.py: parse_text calls TypeAdapter.validate_json with no
try/except), which would make token telemetry unrecoverable on exactly the
failure path FR-1120's retry needs to observe.
"""
import anthropic
import httpx2
import pytest
from anthropic.types import Message, TextBlock, Usage

from app.agents.providers.claude_client import generate


def _fake_settings(**overrides):
    defaults = {"anthropic_api_key": "sk-test-key"}
    defaults.update(overrides)
    return type("S", (), defaults)()


def _fake_message(text="{}", stop_reason="end_turn", input_tokens=100, output_tokens=50,
                   cache_creation_input_tokens=0, cache_read_input_tokens=0, message_id="msg_test"):
    return Message(
        id=message_id,
        content=[TextBlock(type="text", text=text)],
        model="claude-sonnet-5",
        role="assistant",
        stop_reason=stop_reason,
        type="message",
        usage=Usage(
            input_tokens=input_tokens, output_tokens=output_tokens,
            cache_creation_input_tokens=cache_creation_input_tokens,
            cache_read_input_tokens=cache_read_input_tokens,
        ),
    )


@pytest.mark.asyncio
async def test_generate_degraded_when_credentials_missing(monkeypatch):
    monkeypatch.setattr(
        "app.agents.providers.claude_client.get_settings",
        lambda: _fake_settings(anthropic_api_key=None),
    )

    result = await generate("claude-sonnet-5", "sys", "prompt", {"type": "object"})

    assert result.ok is False
    assert result.raw_output is None
    assert result.degraded_reason == "Anthropic API credentials not configured"


@pytest.mark.asyncio
async def test_generate_returns_raw_output_and_real_usage_on_success(monkeypatch):
    monkeypatch.setattr("app.agents.providers.claude_client.get_settings", lambda: _fake_settings())

    async def fake_create(self, **kwargs):
        assert kwargs["model"] == "claude-sonnet-5"
        assert kwargs["system"] == [{"type": "text", "text": "sys", "cache_control": {"type": "ephemeral"}}]
        assert kwargs["messages"] == [{"role": "user", "content": "prompt"}]
        assert kwargs["output_config"] == {"format": {"type": "json_schema", "schema": {"type": "object"}}}
        return _fake_message(
            text='{"agent_id": "analyst_dir"}', stop_reason="end_turn",
            input_tokens=120, output_tokens=45, cache_creation_input_tokens=30, cache_read_input_tokens=10,
            message_id="msg_abc123",
        )

    monkeypatch.setattr(anthropic.resources.messages.messages.AsyncMessages, "create", fake_create)

    result = await generate("claude-sonnet-5", "sys", "prompt", {"type": "object"})

    assert result.ok is True
    assert result.raw_output == '{"agent_id": "analyst_dir"}'
    assert result.stop_reason == "end_turn"
    assert result.tokens_in == 120
    assert result.tokens_out == 45
    assert result.cache_creation_tokens == 30
    assert result.cache_read_tokens == 10
    assert result.request_id == "msg_abc123"
    assert result.latency_ms is not None and result.latency_ms >= 0
    assert result.degraded_reason is None


@pytest.mark.asyncio
async def test_generate_reports_stop_reason_on_truncation(monkeypatch):
    monkeypatch.setattr("app.agents.providers.claude_client.get_settings", lambda: _fake_settings())

    async def fake_create(self, **kwargs):
        return _fake_message(text='{"agent_id": "analy', stop_reason="max_tokens")

    monkeypatch.setattr(anthropic.resources.messages.messages.AsyncMessages, "create", fake_create)

    result = await generate("claude-sonnet-5", "sys", "prompt", {"type": "object"})

    assert result.ok is True
    assert result.stop_reason == "max_tokens"
    # The client never repairs/completes truncated JSON itself — it passes
    # the raw (incomplete) text through unchanged; deciding what to do about
    # it is the provider layer's job (FR-1120 retry).
    assert result.raw_output == '{"agent_id": "analy'


@pytest.mark.asyncio
async def test_generate_reports_stop_reason_on_refusal(monkeypatch):
    monkeypatch.setattr("app.agents.providers.claude_client.get_settings", lambda: _fake_settings())

    async def fake_create(self, **kwargs):
        return Message(
            id="msg_refused", content=[], model="claude-sonnet-5", role="assistant",
            stop_reason="refusal", type="message",
            usage=Usage(input_tokens=50, output_tokens=0),
        )

    monkeypatch.setattr(anthropic.resources.messages.messages.AsyncMessages, "create", fake_create)

    result = await generate("claude-sonnet-5", "sys", "prompt", {"type": "object"})

    assert result.ok is True
    assert result.stop_reason == "refusal"
    assert result.raw_output is None


@pytest.mark.asyncio
async def test_generate_degraded_on_api_error(monkeypatch):
    monkeypatch.setattr("app.agents.providers.claude_client.get_settings", lambda: _fake_settings())

    async def fake_create(self, **kwargs):
        raise anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages"))

    monkeypatch.setattr(anthropic.resources.messages.messages.AsyncMessages, "create", fake_create)

    result = await generate("claude-sonnet-5", "sys", "prompt", {"type": "object"})

    assert result.ok is False
    assert result.raw_output is None
    assert result.degraded_reason is not None


@pytest.mark.asyncio
async def test_generate_preserves_the_real_api_error_body_on_status_error(monkeypatch):
    """Regression for APEXTR-INFRA-030: confirmed live that a real 400 from
    Anthropic (invalid_request_error: additionalProperties must be explicitly
    set to false) was reduced to just 'APIStatusError' with no way to tell
    what was actually wrong -- degraded_reason must carry the real message."""
    monkeypatch.setattr("app.agents.providers.claude_client.get_settings", lambda: _fake_settings())

    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    response = httpx2.Response(400, request=request, json={"type": "error", "error": {"type": "invalid_request_error"}})

    async def fake_create(self, **kwargs):
        raise anthropic.BadRequestError(
            message="output_config.format.schema: For 'object' type, 'additionalProperties' must be explicitly set to false",
            response=response,
            body=None,
        )

    monkeypatch.setattr(anthropic.resources.messages.messages.AsyncMessages, "create", fake_create)

    result = await generate("claude-sonnet-5", "sys", "prompt", {"type": "object"})

    assert result.ok is False
    assert "additionalProperties" in result.degraded_reason
    assert "400" in result.degraded_reason
