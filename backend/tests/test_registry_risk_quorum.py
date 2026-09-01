"""RISK_MODES + compute_risk_quorum — PRD §7.1/§11.5. Spec: APEXTR-INFRA-038,
flipped in Phase 4 M2 (APEXTR-INFRA-047).

Mirrors test coverage already established for SPECIALIST_MODES/
RESEARCH_MODES's own quorum wrappers. pos_risk/event_risk/port_risk/
corr_shield_ag are ACTIVE — port_risk/corr_shield_ag flipped from PAUSED
once Phase 4 M1's real ledger + M2's real DIS/correlation unblocked them,
per Phase 3's own closing summary which named this explicitly. opts_risk
stays PAUSED — its blocker (the still-unresolved Tradier sandbox-fee
question flow also carries) is unrelated to the ledger. A paused seat must
never count toward required_count or be mistaken for a failure.
"""
import uuid
from datetime import UTC, datetime

from app.agents.specialists.registry import RISK_MODES, compute_risk_quorum
from app.pipeline.models import AgentRun


def _run(agent_id, status):
    now = datetime.now(UTC)
    return AgentRun(
        id=uuid.uuid4(), run_id=uuid.uuid4(), agent_id=agent_id, status=status,
        output=None, created_at=now, updated_at=now,
    )


def test_risk_modes_has_exactly_four_active_seats():
    active = {agent_id for agent_id, mode in RISK_MODES.items() if mode == "ACTIVE"}
    paused = {agent_id for agent_id, mode in RISK_MODES.items() if mode == "PAUSED"}

    assert active == {"pos_risk", "event_risk", "port_risk", "corr_shield_ag"}
    assert paused == {"opts_risk"}


def test_compute_risk_quorum_is_met_when_two_of_four_active_seats_complete():
    agent_runs = [
        _run("pos_risk", "COMPLETED"), _run("event_risk", "FAILED"),
        _run("port_risk", "COMPLETED"), _run("corr_shield_ag", "FAILED"),
    ]

    result = compute_risk_quorum(agent_runs)

    assert result.required_count == 4
    assert result.valid_count == 2
    assert result.met is True


def test_compute_risk_quorum_ignores_paused_seats_entirely():
    agent_runs = [
        _run("pos_risk", "FAILED"), _run("event_risk", "FAILED"),
        _run("port_risk", "FAILED"), _run("corr_shield_ag", "FAILED"),
        _run("opts_risk", "NOT_IMPLEMENTED"),
    ]

    result = compute_risk_quorum(agent_runs)

    assert result.required_count == 4
    assert result.valid_count == 0
    assert result.met is False
