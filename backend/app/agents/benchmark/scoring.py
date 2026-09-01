"""Ollama benchmark scoring — PRD FR-1110 / §12.1 specialist output contract.

Spec: APEXTR-INFRA-004. Pure scoring/parsing over pre-recorded fixture
responses — no network calls. The live model run against a real Ollama
container is a separate ops script, not this pytest-gated module.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

MAX_OUTPUT_SLOTS = 4
VALID_RATINGS = {"BULLISH", "BEARISH", "NEUTRAL"}
REQUIRED_FIELDS = ("agent_id", "symbol", "run_id", "signal", "rating", "confidence", "summary")


@dataclass(frozen=True)
class BenchmarkFixture:
    case_id: str
    raw_model_output: str
    latency_ms: float


@dataclass(frozen=True)
class BenchmarkReport:
    model_tag: str
    fixture_count: int
    structured_output_pass_rate: float
    numeric_reliability: float
    latency_p50_ms: float
    latency_p95_ms: float
    latency_p99_ms: float


def _parse_specialist_output(raw: str) -> dict | None:
    try:
        obj = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(obj, dict):
        return None
    if any(field not in obj for field in REQUIRED_FIELDS):
        return None
    if len(obj.get("outputs", [])) > MAX_OUTPUT_SLOTS:
        return None
    return obj


def score_structured_output_pass_rate(fixtures: list[BenchmarkFixture]) -> float:
    if not fixtures:
        raise ValueError("score_structured_output_pass_rate requires at least one fixture")
    passed = sum(1 for f in fixtures if _parse_specialist_output(f.raw_model_output) is not None)
    return passed / len(fixtures)


def score_numeric_reliability(fixtures: list[BenchmarkFixture]) -> float:
    parsed = [_parse_specialist_output(f.raw_model_output) for f in fixtures]
    parsed = [obj for obj in parsed if obj is not None]
    if not parsed:
        return 0.0

    reliable = 0
    for obj in parsed:
        signal = obj.get("signal")
        confidence = obj.get("confidence")
        rating = obj.get("rating")
        if isinstance(signal, bool) or not isinstance(signal, (int, float)) or not (-1 <= signal <= 1):
            continue
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not (0 <= confidence <= 100):
            continue
        if rating not in VALID_RATINGS:
            continue
        reliable += 1
    return reliable / len(parsed)


def score_latency_percentiles(fixtures: list[BenchmarkFixture]) -> tuple[float, float, float]:
    if not fixtures:
        raise ValueError("score_latency_percentiles requires at least one fixture")
    latencies = sorted(f.latency_ms for f in fixtures)

    def _percentile(p: float) -> float:
        index = min(len(latencies) - 1, round(p * (len(latencies) - 1)))
        return latencies[index]

    return _percentile(0.50), _percentile(0.95), _percentile(0.99)


def build_benchmark_report(model_tag: str, fixtures: list[BenchmarkFixture]) -> BenchmarkReport:
    p50, p95, p99 = score_latency_percentiles(fixtures)
    return BenchmarkReport(
        model_tag=model_tag,
        fixture_count=len(fixtures),
        structured_output_pass_rate=score_structured_output_pass_rate(fixtures),
        numeric_reliability=score_numeric_reliability(fixtures),
        latency_p50_ms=p50,
        latency_p95_ms=p95,
        latency_p99_ms=p99,
    )
