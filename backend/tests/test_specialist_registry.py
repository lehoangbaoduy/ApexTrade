"""Specialist mode registry + Analyst quorum — PRD §11.5. Spec: APEXTR-INFRA-016.

compute_quorum/RESEARCH_MODES/compute_research_quorum added by APEXTR-INFRA-034
(Phase 2 M2): compute_analyst_quorum is now a thin wrapper over the generic
compute_quorum(modes, agent_runs), so a second division's quorum rule doesn't
need a copy-paste fork.
"""
import uuid
from datetime import UTC, datetime

from app.agents.specialists.registry import (
    RESEARCH_MODES,
    SPECIALIST_MODES,
    compute_analyst_quorum,
    compute_quorum,
    compute_research_quorum,
)
from app.pipeline.models import AgentRun


def _run(agent_id, status):
    now = datetime.now(UTC)
    return AgentRun(
        id=uuid.uuid4(), run_id=uuid.uuid4(), agent_id=agent_id, status=status,
        output=None, created_at=now, updated_at=now,
    )


def test_flow_is_registered_as_paused():
    assert SPECIALIST_MODES["flow"] == "PAUSED"


def test_news_tech_macro_are_active():
    assert SPECIALIST_MODES["news"] == "ACTIVE"
    assert SPECIALIST_MODES["tech"] == "ACTIVE"
    assert SPECIALIST_MODES["macro"] == "ACTIVE"


def test_quorum_met_when_all_three_active_specialists_completed():
    runs = [_run("news", "COMPLETED"), _run("tech", "COMPLETED"), _run("macro", "COMPLETED"), _run("flow", "NOT_IMPLEMENTED")]

    result = compute_analyst_quorum(runs)

    assert result.required_count == 3
    assert result.valid_count == 3
    assert result.met is True


def test_quorum_met_with_two_of_three_completed():
    runs = [_run("news", "COMPLETED"), _run("tech", "COMPLETED"), _run("macro", "FAILED"), _run("flow", "NOT_IMPLEMENTED")]

    result = compute_analyst_quorum(runs)

    assert result.valid_count == 2
    assert result.met is True


def test_quorum_not_met_with_only_one_of_three_completed():
    runs = [_run("news", "COMPLETED"), _run("tech", "FAILED"), _run("macro", "FAILED"), _run("flow", "NOT_IMPLEMENTED")]

    result = compute_analyst_quorum(runs)

    assert result.valid_count == 1
    assert result.met is False


def test_flow_paused_status_never_counts_toward_required_or_valid():
    # Even if flow's row were somehow marked COMPLETED, it must not count —
    # flow is excluded from required_ids entirely, not merely unmet.
    runs = [_run("news", "COMPLETED"), _run("flow", "COMPLETED")]

    result = compute_analyst_quorum(runs)

    assert result.required_count == 3
    assert result.valid_count == 1


def test_quorum_not_met_with_no_agent_runs_at_all():
    result = compute_analyst_quorum([])

    assert result.valid_count == 0
    assert result.met is False


# --- compute_quorum generalization (APEXTR-INFRA-034) -----------------------

def test_research_modes_has_bull_and_bear_active():
    assert RESEARCH_MODES == {"bull_researcher": "ACTIVE", "bear_researcher": "ACTIVE"}


def test_compute_quorum_matches_compute_analyst_quorum_for_analyst_modes():
    runs = [_run("news", "COMPLETED"), _run("tech", "COMPLETED"), _run("macro", "FAILED"), _run("flow", "NOT_IMPLEMENTED")]

    assert compute_quorum(SPECIALIST_MODES, runs) == compute_analyst_quorum(runs)


def test_compute_research_quorum_met_with_both_researchers_completed():
    runs = [_run("bull_researcher", "COMPLETED"), _run("bear_researcher", "COMPLETED")]

    result = compute_research_quorum(runs)

    assert result.required_count == 2
    assert result.valid_count == 2
    assert result.met is True


def test_compute_research_quorum_met_with_one_of_two_completed():
    runs = [_run("bull_researcher", "COMPLETED"), _run("bear_researcher", "FAILED")]

    result = compute_research_quorum(runs)

    assert result.valid_count == 1
    assert result.met is True


def test_compute_research_quorum_not_met_with_neither_completed():
    runs = [_run("bull_researcher", "FAILED"), _run("bear_researcher", "FAILED")]

    result = compute_research_quorum(runs)

    assert result.met is False
