import pytest

from app.market.health import PROVIDER_HEALTH_LIFECYCLE, RECOVERY_THRESHOLD, evaluate_probe
from app.auth.state_machine import InvalidTransition

# Cases below are exactly what mcp__harness-os__generate_tests enumerated from
# APEXTR-DOM-003's provider_health_lifecycle state machine.
PROVIDER_HEALTH_CASES = [
    ("HEALTHY", "DEGRADED", True),
    ("HEALTHY", "UNAVAILABLE", True),
    ("DEGRADED", "HEALTHY", True),
    ("DEGRADED", "UNAVAILABLE", True),
    ("UNAVAILABLE", "HEALTHY", True),
    ("UNAVAILABLE", "DEGRADED", True),
    ("HEALTHY", "HEALTHY", False),
    ("DEGRADED", "DEGRADED", False),
    ("UNAVAILABLE", "UNAVAILABLE", False),
]


@pytest.mark.parametrize("current,target,expected_valid", PROVIDER_HEALTH_CASES)
def test_provider_health_lifecycle_transitions(current, target, expected_valid):
    if expected_valid:
        assert PROVIDER_HEALTH_LIFECYCLE.transition(current, target) == target
    else:
        with pytest.raises(InvalidTransition):
            PROVIDER_HEALTH_LIFECYCLE.transition(current, target)


def test_recovery_threshold_is_three_per_PRD_section_13_8():
    assert RECOVERY_THRESHOLD == 3


@pytest.mark.parametrize("current_status", ["HEALTHY", "DEGRADED", "UNAVAILABLE"])
def test_single_failure_always_resets_counter_to_zero(current_status):
    status, count = evaluate_probe(current_status, consecutive_successes=2, probe_success=False)
    assert count == 0


def test_healthy_provider_stays_healthy_on_success():
    status, count = evaluate_probe("HEALTHY", consecutive_successes=0, probe_success=True)
    assert status == "HEALTHY"
    assert count == 0


def test_healthy_provider_demotes_to_degraded_on_single_failure():
    status, count = evaluate_probe("HEALTHY", consecutive_successes=0, probe_success=False)
    assert status == "DEGRADED"


def test_degraded_provider_escalates_to_unavailable_on_next_failure():
    status, count = evaluate_probe("DEGRADED", consecutive_successes=0, probe_success=False)
    assert status == "UNAVAILABLE"


def test_unavailable_provider_stays_unavailable_on_failure():
    status, count = evaluate_probe("UNAVAILABLE", consecutive_successes=0, probe_success=False)
    assert status == "UNAVAILABLE"


def test_degraded_provider_does_not_recover_before_three_consecutive_successes():
    status, count = evaluate_probe("DEGRADED", consecutive_successes=0, probe_success=True)
    assert status == "DEGRADED"
    assert count == 1

    status, count = evaluate_probe(status, consecutive_successes=count, probe_success=True)
    assert status == "DEGRADED"
    assert count == 2


def test_degraded_provider_recovers_to_healthy_on_third_consecutive_success():
    status, count = "DEGRADED", 2
    status, count = evaluate_probe(status, consecutive_successes=count, probe_success=True)
    assert status == "HEALTHY"
    assert count == 0


def test_unavailable_provider_recovers_to_healthy_on_third_consecutive_success():
    status, count = "UNAVAILABLE", 2
    status, count = evaluate_probe(status, consecutive_successes=count, probe_success=True)
    assert status == "HEALTHY"
    assert count == 0


def test_streak_broken_by_failure_must_restart_from_zero():
    # Two successes, then a failure, then two more successes: still short of
    # the 3-in-a-row requirement because the failure reset the count.
    status, count = evaluate_probe("UNAVAILABLE", consecutive_successes=0, probe_success=True)
    status, count = evaluate_probe(status, consecutive_successes=count, probe_success=True)
    assert count == 2

    status, count = evaluate_probe(status, consecutive_successes=count, probe_success=False)
    assert status == "UNAVAILABLE"
    assert count == 0

    status, count = evaluate_probe(status, consecutive_successes=count, probe_success=True)
    status, count = evaluate_probe(status, consecutive_successes=count, probe_success=True)
    assert status == "UNAVAILABLE"
    assert count == 2


def test_every_transition_evaluate_probe_can_produce_is_a_valid_state_machine_transition():
    for current in ("HEALTHY", "DEGRADED", "UNAVAILABLE"):
        for probe_success in (True, False):
            new_status, _ = evaluate_probe(current, consecutive_successes=RECOVERY_THRESHOLD - 1, probe_success=probe_success)
            if new_status != current:
                assert PROVIDER_HEALTH_LIFECYCLE.is_valid(current, new_status)
