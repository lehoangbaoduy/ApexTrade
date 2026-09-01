"""Shared Director-synthesis math, extracted from analyst_director.py so a
second Director (Research) doesn't need a copy-paste fork. Spec:
APEXTR-INFRA-034.

Parameterized by a plain `modes` dict (not tied to SPECIALIST_MODES) to prove
it is genuinely reusable across divisions — these tests exercise it with a
Research-shaped modes dict, distinct from Analyst's.
"""
import uuid
from datetime import UTC, datetime

from app.agents.directors.synthesis_helpers import (
    build_member_contributions,
    compute_agreement_pct,
    filter_evidence_ids,
    normalize_weights,
    valid_specialist_runs,
)
from app.pipeline.models import AgentRun

_RESEARCH_MODES = {"bull_researcher": "ACTIVE", "bear_researcher": "ACTIVE"}


def _run(agent_id, status, rating=None, confidence=70, evidence_ids=()):
    now = datetime.now(UTC)
    output = None
    if rating is not None:
        output = {
            "rating": rating,
            "confidence": confidence,
            "evidence": [{"evidence_id": eid} for eid in evidence_ids],
        }
    return AgentRun(
        id=uuid.uuid4(), run_id=uuid.uuid4(), agent_id=agent_id, status=status,
        output=output, created_at=now, updated_at=now,
    )


def test_valid_specialist_runs_filters_by_the_given_modes_dict_not_a_global():
    runs = [_run("bull_researcher", "COMPLETED", rating="BULLISH"),
            _run("bear_researcher", "FAILED"),
            _run("news", "COMPLETED", rating="BULLISH")]  # not in _RESEARCH_MODES at all

    valid = valid_specialist_runs(runs, _RESEARCH_MODES)

    assert [r.agent_id for r in valid] == ["bull_researcher"]


def test_compute_agreement_pct_is_plurality_share():
    valid = [_run("bull_researcher", "COMPLETED", rating="BULLISH"),
             _run("bear_researcher", "COMPLETED", rating="BEARISH")]

    assert compute_agreement_pct(valid) == 50


def test_normalize_weights_sums_to_100():
    weights = normalize_weights(["bull_researcher", "bear_researcher"])

    assert sum(weights.values()) == 100
    assert weights["bull_researcher"] == 50
    assert weights["bear_researcher"] == 50


def test_build_member_contributions_includes_every_agent_run_zero_weight_when_invalid():
    valid = [_run("bull_researcher", "COMPLETED", rating="BULLISH")]
    agent_runs = valid + [_run("bear_researcher", "FAILED")]

    contributions = build_member_contributions(agent_runs, valid)
    by_id = {c["agent_id"]: c for c in contributions}

    assert by_id["bull_researcher"]["weight_pct"] == 100
    assert by_id["bear_researcher"]["weight_pct"] == 0
    assert by_id["bear_researcher"]["rating"] is None


def test_filter_evidence_ids_drops_ids_not_present_in_valid_runs_evidence():
    valid = [_run("bull_researcher", "COMPLETED", rating="BULLISH", evidence_ids=["ev-1"])]

    assert filter_evidence_ids(["ev-1", "ev-hallucinated"], valid) == ["ev-1"]
