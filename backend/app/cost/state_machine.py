from app.auth.state_machine import StateMachine

# PRD §22.5 / handoff §15 budget preflight: reserve -> (call) -> record actual
# OR release. Both completed and released are terminal.
LLM_SPEND_LIFECYCLE = StateMachine(
    "LlmSpendLifecycle",
    {
        "reserved": {"completed", "released"},
        "completed": set(),
        "released": set(),
    },
)
