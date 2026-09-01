"""Benchmark orchestration entrypoint — PRD FR-1110. Spec: APEXTR-INFRA-005."""
import pytest

from app.agents.benchmark.run_benchmark import run_benchmark
from app.agents.benchmark.task_fixtures import BenchmarkTask
from app.agents.providers.ollama_client import GenerateResult


@pytest.mark.asyncio
async def test_run_benchmark_builds_report_from_generate_results(monkeypatch):
    tasks = (
        BenchmarkTask(case_id="a", agent_id="tech", system_prompt="sys", prompt="p1"),
        BenchmarkTask(case_id="b", agent_id="news", system_prompt="sys", prompt="p2"),
    )

    calls = []

    async def fake_generate(model_tag, system_prompt, prompt):
        calls.append((model_tag, system_prompt, prompt))
        return GenerateResult(ok=True, raw_output='{"agent_id": "tech"}', tokens_in=5, tokens_out=7, latency_ms=42.0, degraded_reason=None)

    monkeypatch.setattr("app.agents.benchmark.run_benchmark.generate", fake_generate)

    report = await run_benchmark("qwen3:8b-q4_K_M", tasks=tasks)

    assert report.model_tag == "qwen3:8b-q4_K_M"
    assert report.fixture_count == 2
    assert len(calls) == 2
    assert calls[0] == ("qwen3:8b-q4_K_M", "sys", "p1")


@pytest.mark.asyncio
async def test_run_benchmark_treats_degraded_generate_as_a_failing_fixture(monkeypatch):
    tasks = (BenchmarkTask(case_id="a", agent_id="tech", system_prompt="sys", prompt="p1"),)

    async def fake_generate(model_tag, system_prompt, prompt):
        return GenerateResult(ok=False, raw_output=None, tokens_in=None, tokens_out=None, latency_ms=None, degraded_reason="timed out")

    monkeypatch.setattr("app.agents.benchmark.run_benchmark.generate", fake_generate)

    report = await run_benchmark("qwen3:8b-q4_K_M", tasks=tasks)

    assert report.fixture_count == 1
    assert report.structured_output_pass_rate == 0.0
