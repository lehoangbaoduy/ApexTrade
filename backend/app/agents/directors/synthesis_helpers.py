"""Shared Director-synthesis math — extracted from analyst_director.py so a
second Director (Research, APEXTR-INFRA-034) doesn't need a copy-paste fork.
Spec: APEXTR-INFRA-020 / APEXTR-INFRA-034.

Only valid_specialist_runs is parameterized by a `modes` dict — the other
four functions operate purely on already-filtered AgentRun lists / plain
values and never referenced SPECIALIST_MODES to begin with.

agreement_pct is the pool-internal plurality share among valid (Active +
COMPLETED) specialists' ratings, computed BEFORE the Director LLM call —
see analyst_director.py's module docstring for why this must not depend on
the LLM's own chosen stance.

member_contributions uses equal-weight normalization among valid specialists,
largest-remainder rounding to land on exactly 100. Every division member
appears in the trace, including PAUSED/FAILED/NOT_IMPLEMENTED rows at
weight_pct=0, per PRD §11.8's "shadow/malformed/failed outputs receive 0".
"""
from collections import Counter
from typing import Any

from app.pipeline.models import AgentRun


def valid_specialist_runs(agent_runs: list[AgentRun], modes: dict[str, str]) -> list[AgentRun]:
    required_ids = {agent_id for agent_id, mode in modes.items() if mode == "ACTIVE"}
    return [r for r in agent_runs if r.agent_id in required_ids and r.status == "COMPLETED"]


def compute_agreement_pct(valid_runs: list[AgentRun]) -> int:
    if not valid_runs:
        return 0
    counts = Counter(r.output["rating"] for r in valid_runs)
    plurality_count = max(counts.values())
    return round(100 * plurality_count / len(valid_runs))


def normalize_weights(agent_ids: list[str]) -> dict[str, int]:
    # Largest-remainder method over equal shares. Every share has the same
    # fractional remainder here (they're all equal), so the tie-break for
    # who gets the leftover point is arbitrary either way — sorted order
    # keeps it deterministic.
    n = len(agent_ids)
    if n == 0:
        return {}
    base = 100 // n
    remainder = 100 - base * n
    weights = dict.fromkeys(agent_ids, base)
    for agent_id in sorted(agent_ids)[:remainder]:
        weights[agent_id] += 1
    return weights


def build_member_contributions(
    agent_runs: list[AgentRun], valid_runs: list[AgentRun]
) -> list[dict[str, Any]]:
    valid_by_id = {r.agent_id: r for r in valid_runs}
    weights = normalize_weights(list(valid_by_id.keys()))

    contributions = []
    for run in agent_runs:
        if run.agent_id in valid_by_id:
            output = valid_by_id[run.agent_id].output
            contributions.append({
                "agent_id": run.agent_id,
                "weight_pct": weights[run.agent_id],
                "rating": output["rating"],
                "confidence": output["confidence"],
            })
        else:
            contributions.append({
                "agent_id": run.agent_id, "weight_pct": 0, "rating": None, "confidence": None,
            })
    return contributions


def filter_evidence_ids(candidate_ids: list[str], valid_runs: list[AgentRun]) -> list[str]:
    pool = {item["evidence_id"] for r in valid_runs for item in (r.output.get("evidence") or [])}
    return [eid for eid in candidate_ids if eid in pool]
