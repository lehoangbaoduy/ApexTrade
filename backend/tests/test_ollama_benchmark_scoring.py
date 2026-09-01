"""Ollama benchmark scoring — PRD FR-1110 / §12.1 specialist output contract.

Spec: APEXTR-INFRA-004.
"""
import json

import pytest

from app.agents.benchmark.scoring import (
    BenchmarkFixture,
    build_benchmark_report,
    score_latency_percentiles,
    score_numeric_reliability,
    score_structured_output_pass_rate,
)


def _valid_output(**overrides):
    base = {
        "agent_id": "tech",
        "symbol": "NVDA",
        "run_id": "11111111-1111-1111-1111-111111111111",
        "signal": 0.62,
        "rating": "BULLISH",
        "confidence": 78,
        "summary": "Price above VWAP and 50 EMA.",
        "evidence": [],
        "contradictions": [],
        "outputs": [{"label": "Trend", "value": "Bullish"}],
        "fresh_until": "2026-08-24T14:00:00-04:00",
    }
    base.update(overrides)
    return json.dumps(base)


def test_structured_output_pass_rate_counts_only_valid_json_matching_schema():
    fixtures = [
        BenchmarkFixture(case_id="a", raw_model_output=_valid_output(), latency_ms=800),
        BenchmarkFixture(case_id="b", raw_model_output="not json at all", latency_ms=900),
        BenchmarkFixture(case_id="c", raw_model_output=json.dumps({"agent_id": "tech"}), latency_ms=850),
    ]

    rate = score_structured_output_pass_rate(fixtures)

    assert rate == pytest.approx(1 / 3)


def test_structured_output_pass_rate_rejects_more_than_four_output_slots():
    too_many_outputs = _valid_output(outputs=[{"label": f"L{i}", "value": i} for i in range(5)])
    fixtures = [BenchmarkFixture(case_id="a", raw_model_output=too_many_outputs, latency_ms=800)]

    rate = score_structured_output_pass_rate(fixtures)

    assert rate == 0.0


def test_structured_output_pass_rate_requires_at_least_one_fixture():
    with pytest.raises(ValueError):
        score_structured_output_pass_rate([])


def test_numeric_reliability_flags_out_of_range_signal_and_confidence():
    fixtures = [
        BenchmarkFixture(case_id="a", raw_model_output=_valid_output(), latency_ms=800),
        BenchmarkFixture(case_id="b", raw_model_output=_valid_output(signal=4.2), latency_ms=800),
        BenchmarkFixture(case_id="c", raw_model_output=_valid_output(confidence=150), latency_ms=800),
        BenchmarkFixture(case_id="d", raw_model_output=_valid_output(rating="MAYBE"), latency_ms=800),
    ]

    reliability = score_numeric_reliability(fixtures)

    assert reliability == pytest.approx(1 / 4)


def test_numeric_reliability_is_zero_when_nothing_parses():
    fixtures = [BenchmarkFixture(case_id="a", raw_model_output="garbage", latency_ms=800)]

    assert score_numeric_reliability(fixtures) == 0.0


def test_numeric_reliability_rejects_bool_signal_even_though_bool_is_an_int_subclass():
    fixtures = [BenchmarkFixture(case_id="a", raw_model_output=_valid_output(signal=True), latency_ms=800)]

    assert score_numeric_reliability(fixtures) == 0.0


def test_numeric_reliability_accepts_signal_and_confidence_at_their_exact_boundaries():
    fixtures = [
        BenchmarkFixture(case_id="a", raw_model_output=_valid_output(signal=-1, confidence=0), latency_ms=800),
        BenchmarkFixture(case_id="b", raw_model_output=_valid_output(signal=1, confidence=100), latency_ms=800),
    ]

    assert score_numeric_reliability(fixtures) == 1.0


def test_latency_percentiles_over_a_known_distribution():
    fixtures = [
        BenchmarkFixture(case_id=str(i), raw_model_output=_valid_output(), latency_ms=latency)
        for i, latency in enumerate([100, 200, 300, 400, 500, 600, 700, 800, 900, 1000])
    ]

    p50, p95, p99 = score_latency_percentiles(fixtures)

    assert p50 == 500
    assert p95 == 1000
    assert p99 == 1000


def test_latency_percentiles_requires_at_least_one_fixture():
    with pytest.raises(ValueError):
        score_latency_percentiles([])


def test_build_benchmark_report_aggregates_all_three_scores():
    fixtures = [
        BenchmarkFixture(case_id="a", raw_model_output=_valid_output(), latency_ms=500),
        BenchmarkFixture(case_id="b", raw_model_output="not json", latency_ms=900),
    ]

    report = build_benchmark_report("qwen3:8b-q4_K_M", fixtures)

    assert report.model_tag == "qwen3:8b-q4_K_M"
    assert report.fixture_count == 2
    assert report.structured_output_pass_rate == pytest.approx(0.5)
    assert report.numeric_reliability == pytest.approx(1.0)
    assert report.latency_p50_ms == 500
    assert report.latency_p95_ms == 900
    assert report.latency_p99_ms == 900
