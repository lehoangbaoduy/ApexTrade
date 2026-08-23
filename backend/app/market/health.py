from app.auth.state_machine import StateMachine

# PRD §13.8: HEALTHY -> DEGRADED -> UNAVAILABLE escalation, with auto-recovery
# to HEALTHY after RECOVERY_THRESHOLD consecutive successful checks (D59).
# All six pairwise transitions are structurally valid; evaluate_probe below
# encodes which of them the health-probe policy actually produces.
PROVIDER_HEALTH_LIFECYCLE = StateMachine(
    "ProviderHealthLifecycle",
    {
        "HEALTHY": {"DEGRADED", "UNAVAILABLE"},
        "DEGRADED": {"HEALTHY", "UNAVAILABLE"},
        "UNAVAILABLE": {"HEALTHY", "DEGRADED"},
    },
)

RECOVERY_THRESHOLD = 3


def evaluate_probe(current_status: str, consecutive_successes: int, probe_success: bool) -> tuple[str, int]:
    """Apply one health-probe result to a provider's current state.

    Returns (new_status, new_consecutive_successes). A single failure always
    resets the streak to zero (D59 requires 3 *consecutive* successes — a
    broken streak restarts from scratch, it does not carry over).
    """
    if not probe_success:
        if current_status == "HEALTHY":
            return "DEGRADED", 0
        if current_status == "DEGRADED":
            return "UNAVAILABLE", 0
        return "UNAVAILABLE", 0

    if current_status == "HEALTHY":
        return "HEALTHY", 0

    new_count = consecutive_successes + 1
    if new_count >= RECOVERY_THRESHOLD:
        return "HEALTHY", 0
    return current_status, new_count
