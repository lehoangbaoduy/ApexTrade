"""Pipeline run/stage lifecycles. Spec: APEXTR-INFRA-009."""
from app.auth.state_machine import StateMachine

PIPELINE_RUN_LIFECYCLE = StateMachine(
    "PipelineRunLifecycle",
    {
        "QUEUED": {"RUNNING", "CANCELED"},
        "RUNNING": {"COMPLETED", "FAILED", "CANCELED", "NO_TRADE"},
    },
)

# NOT_IMPLEMENTED has no outgoing transitions — it marks the three
# Phase-1-unbuilt stages (RESEARCH_DEBATE, RISK_APPROVAL, TRADE_CONSTRUCTION)
# and is never entered from, or exited to, any other state.
PIPELINE_STAGE_LIFECYCLE = StateMachine(
    "PipelineStageLifecycle",
    {
        "QUEUED": {"RUNNING", "SKIPPED"},
        "RUNNING": {"COMPLETED", "FAILED", "SKIPPED"},
    },
)
