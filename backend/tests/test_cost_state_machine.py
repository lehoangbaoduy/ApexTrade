import pytest

from app.auth.state_machine import InvalidTransition
from app.cost.state_machine import LLM_SPEND_LIFECYCLE

# Cases below are exactly what mcp__harness-os__generate_tests enumerated
# from APEXTR-DOM-004's llm_spend_lifecycle state machine.
LLM_SPEND_CASES = [
    ("reserved", "completed", True),
    ("reserved", "released", True),
    ("completed", "reserved", False),
    ("completed", "released", False),
    ("released", "reserved", False),
    ("released", "completed", False),
]


@pytest.mark.parametrize("current,target,expected_valid", LLM_SPEND_CASES)
def test_llm_spend_lifecycle_transitions(current, target, expected_valid):
    if expected_valid:
        assert LLM_SPEND_LIFECYCLE.transition(current, target) == target
    else:
        with pytest.raises(InvalidTransition):
            LLM_SPEND_LIFECYCLE.transition(current, target)
