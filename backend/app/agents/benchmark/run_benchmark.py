"""Ollama benchmark orchestration — PRD FR-1110. Spec: APEXTR-INFRA-005.

Manual, non-CI live run against a real Ollama container to grade a
candidate model before it is pinned as the production specialist model.
Not part of the pytest suite's own test commands — it needs a pulled model
and takes real wall-clock time, so it's invoked directly:

    python -m app.agents.benchmark.run_benchmark [model_tag]
"""
import asyncio
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict

from app.agents.benchmark.scoring import BenchmarkFixture, BenchmarkReport, build_benchmark_report
from app.agents.providers.ollama_client import generate
from app.agents.benchmark.task_fixtures import TASK_FIXTURES, BenchmarkTask

DEFAULT_MODEL_TAG = "qwen3:8b-q4_K_M"


async def run_benchmark(model_tag: str, tasks: Sequence[BenchmarkTask] = TASK_FIXTURES) -> BenchmarkReport:
    fixtures: list[BenchmarkFixture] = []
    for task in tasks:
        result = await generate(model_tag, task.system_prompt, task.prompt)
        fixtures.append(
            BenchmarkFixture(
                case_id=task.case_id,
                raw_model_output=result.raw_output or "",
                latency_ms=result.latency_ms or 0.0,
            )
        )
    return build_benchmark_report(model_tag, fixtures)


async def _main() -> None:
    model_tag = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_MODEL_TAG
    report = await run_benchmark(model_tag)
    print(json.dumps(asdict(report), indent=2))


if __name__ == "__main__":
    asyncio.run(_main())
