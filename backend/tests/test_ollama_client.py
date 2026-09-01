"""Ollama /api/generate client — PRD FR-1110. Spec: APEXTR-INFRA-007.

Relocated from app/agents/benchmark/ into the runtime providers package;
extended to capture Ollama's real prompt_eval_count/eval_count fields.
"""
import httpx
import pytest

from app.agents.providers.ollama_client import generate


def _fake_settings(**overrides):
    defaults = {"ollama_base_url": "http://ollama:11434"}
    defaults.update(overrides)
    return type("S", (), defaults)()


@pytest.mark.asyncio
async def test_generate_returns_raw_output_and_real_token_counts_on_success(monkeypatch):
    monkeypatch.setattr("app.agents.providers.ollama_client.get_settings", lambda: _fake_settings())

    async def fake_post(self, url, **kwargs):
        assert url == "http://ollama:11434/api/generate"
        assert kwargs["json"]["model"] == "qwen3:8b-q4_K_M"
        assert kwargs["json"]["stream"] is False
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"response": '{"agent_id": "tech"}', "prompt_eval_count": 23, "eval_count": 333, "done": True},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    result = await generate("qwen3:8b-q4_K_M", "system prompt", "user prompt")

    assert result.ok is True
    assert result.raw_output == '{"agent_id": "tech"}'
    assert result.tokens_in == 23
    assert result.tokens_out == 333
    assert result.latency_ms is not None and result.latency_ms >= 0
    assert result.degraded_reason is None


@pytest.mark.asyncio
async def test_generate_defaults_token_counts_to_zero_when_ollama_omits_them(monkeypatch):
    monkeypatch.setattr("app.agents.providers.ollama_client.get_settings", lambda: _fake_settings())

    async def fake_post(self, url, **kwargs):
        return httpx.Response(200, request=httpx.Request("POST", url), json={"response": "hi", "done": True})

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    result = await generate("qwen3:8b-q4_K_M", "system", "prompt")

    assert result.ok is True
    assert result.tokens_in == 0
    assert result.tokens_out == 0


@pytest.mark.asyncio
async def test_generate_degraded_on_non_200(monkeypatch):
    monkeypatch.setattr("app.agents.providers.ollama_client.get_settings", lambda: _fake_settings())

    async def fake_post(self, url, **kwargs):
        return httpx.Response(500, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    result = await generate("qwen3:8b-q4_K_M", "system", "prompt")

    assert result.ok is False
    assert result.raw_output is None
    assert result.degraded_reason is not None


@pytest.mark.asyncio
async def test_generate_degraded_on_network_error(monkeypatch):
    monkeypatch.setattr("app.agents.providers.ollama_client.get_settings", lambda: _fake_settings())

    async def fake_post(self, url, **kwargs):
        raise httpx.ConnectTimeout("timed out")

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    result = await generate("qwen3:8b-q4_K_M", "system", "prompt")

    assert result.ok is False
    assert result.degraded_reason is not None


@pytest.mark.asyncio
async def test_generate_degraded_when_response_field_missing(monkeypatch):
    monkeypatch.setattr("app.agents.providers.ollama_client.get_settings", lambda: _fake_settings())

    async def fake_post(self, url, **kwargs):
        return httpx.Response(200, request=httpx.Request("POST", url), json={"done": True})

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    result = await generate("qwen3:8b-q4_K_M", "system", "prompt")

    assert result.ok is False
    assert result.raw_output is None
    assert result.degraded_reason is not None


@pytest.mark.asyncio
async def test_generate_degraded_on_invalid_json_body(monkeypatch):
    monkeypatch.setattr("app.agents.providers.ollama_client.get_settings", lambda: _fake_settings())

    async def fake_post(self, url, **kwargs):
        return httpx.Response(200, request=httpx.Request("POST", url), text="<html>error</html>")

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    result = await generate("qwen3:8b-q4_K_M", "system", "prompt")

    assert result.ok is False
    assert result.degraded_reason is not None
