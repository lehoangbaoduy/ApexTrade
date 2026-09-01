"""Benchmark task fixtures for the 4 base Analyst specialist roles.

PRD FR-1110 / §12.1. Spec: APEXTR-INFRA-005. Roles/scenarios grounded in
frontend/js/data.jsx's AGENTS (news/tech/flow/macro).
"""
from dataclasses import dataclass

_OUTPUT_SCHEMA_INSTRUCTIONS = (
    "Respond with ONLY a single JSON object, no markdown fences, no prose, "
    'matching exactly this shape: {"agent_id": string, "symbol": string, '
    '"run_id": string, "signal": number in [-1,1], "rating": one of '
    'BULLISH|BEARISH|NEUTRAL, "confidence": integer 0-100, "summary": string, '
    '"evidence": [], "contradictions": [], "outputs": array of at most 4 '
    '{"label": string, "value": string or number}, "fresh_until": ISO 8601 '
    "timestamp string}."
)


@dataclass(frozen=True)
class BenchmarkTask:
    case_id: str
    agent_id: str
    system_prompt: str
    prompt: str


def _system_prompt(role_description: str) -> str:
    return f"You are an ApexTrade {role_description} {_OUTPUT_SCHEMA_INSTRUCTIONS}"


TASK_FIXTURES: tuple[BenchmarkTask, ...] = (
    BenchmarkTask(
        case_id="news-nvda-earnings-beat",
        agent_id="news",
        system_prompt=_system_prompt("News Momentum Intelligence analyst."),
        prompt=(
            "NVDA reported Q2 EPS of $0.95 vs $0.85 consensus, revenue beat by 6%, "
            "and guided next quarter above consensus. The stock is up 4% "
            "pre-market on 3x average volume. Analyze for symbol NVDA, run_id "
            "22222222-2222-2222-2222-222222222222."
        ),
    ),
    BenchmarkTask(
        case_id="tech-aapl-breakout",
        agent_id="tech",
        system_prompt=_system_prompt("Technical Analysis Intelligence analyst."),
        prompt=(
            "AAPL broke above its 50-day EMA on 2x average volume, RSI is at 68, "
            "forming a bull flag on the daily chart after a 3-week consolidation. "
            "Analyze for symbol AAPL, run_id 33333333-3333-3333-3333-333333333333."
        ),
    ),
    BenchmarkTask(
        case_id="flow-tsla-unusual-calls",
        agent_id="flow",
        system_prompt=_system_prompt("Options Flow Intelligence analyst."),
        prompt=(
            "TSLA shows unusual call buying at the $260 strike expiring in 2 "
            "weeks, 10x average open interest, and dealer gamma exposure has "
            "turned positive above $255. Analyze for symbol TSLA, run_id "
            "44444444-4444-4444-4444-444444444444."
        ),
    ),
    BenchmarkTask(
        case_id="macro-spy-fomc",
        agent_id="macro",
        system_prompt=_system_prompt("Macro & Earnings Intelligence analyst."),
        prompt=(
            "The Fed held rates steady but signaled two cuts in 2027, CPI came "
            "in at 2.4% YoY vs 2.6% expected, and the 10Y Treasury yield fell "
            "12bps. Analyze the market regime impact for symbol SPY, run_id "
            "55555555-5555-5555-5555-555555555555."
        ),
    ),
)
