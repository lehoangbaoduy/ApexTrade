import pytest

from app.auth.state_machine import (
    PASSWORD_RESET_TOKEN_LIFECYCLE,
    REFRESH_TOKEN_LIFECYCLE,
    InvalidTransition,
)

# Cases below are exactly what mcp__harness-os__generate_tests enumerated from
# APEXTR-DOM-001's stateMachines — every reachable and unreachable transition
# pair, valid ones must succeed and invalid ones must raise.

REFRESH_TOKEN_CASES = [
    ("active", "rotated", True),
    ("active", "revoked", True),
    ("active", "expired", True),
    ("rotated", "active", False),
    ("rotated", "revoked", True),
    ("rotated", "expired", False),
    ("revoked", "active", False),
    ("revoked", "rotated", False),
    ("revoked", "expired", False),
    ("expired", "active", False),
    ("expired", "rotated", False),
    ("expired", "revoked", False),
]

PASSWORD_RESET_TOKEN_CASES = [
    ("issued", "used", True),
    ("issued", "expired", True),
    ("used", "issued", False),
    ("used", "expired", False),
    ("expired", "issued", False),
    ("expired", "used", False),
]


@pytest.mark.parametrize("current,target,expected_valid", REFRESH_TOKEN_CASES)
def test_refresh_token_lifecycle_transitions(current, target, expected_valid):
    if expected_valid:
        assert REFRESH_TOKEN_LIFECYCLE.transition(current, target) == target
    else:
        with pytest.raises(InvalidTransition):
            REFRESH_TOKEN_LIFECYCLE.transition(current, target)


@pytest.mark.parametrize("current,target,expected_valid", PASSWORD_RESET_TOKEN_CASES)
def test_password_reset_token_lifecycle_transitions(current, target, expected_valid):
    if expected_valid:
        assert PASSWORD_RESET_TOKEN_LIFECYCLE.transition(current, target) == target
    else:
        with pytest.raises(InvalidTransition):
            PASSWORD_RESET_TOKEN_LIFECYCLE.transition(current, target)
