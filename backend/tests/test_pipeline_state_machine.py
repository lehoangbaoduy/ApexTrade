"""Pipeline run/stage lifecycle state machines. Spec: APEXTR-INFRA-009."""
import pytest

from app.auth.state_machine import InvalidTransition
from app.pipeline.state_machine import PIPELINE_RUN_LIFECYCLE, PIPELINE_STAGE_LIFECYCLE


@pytest.mark.parametrize("current,target", [
    ("QUEUED", "RUNNING"),
    ("QUEUED", "CANCELED"),
    ("RUNNING", "COMPLETED"),
    ("RUNNING", "FAILED"),
    ("RUNNING", "CANCELED"),
    ("RUNNING", "NO_TRADE"),
])
def test_pipeline_run_lifecycle_allows_documented_transitions(current, target):
    assert PIPELINE_RUN_LIFECYCLE.transition(current, target) == target


@pytest.mark.parametrize("current,target", [
    ("QUEUED", "COMPLETED"),
    ("QUEUED", "NO_TRADE"),
    ("COMPLETED", "RUNNING"),
    ("FAILED", "RUNNING"),
    ("CANCELED", "RUNNING"),
    ("NO_TRADE", "RUNNING"),
])
def test_pipeline_run_lifecycle_rejects_undocumented_transitions(current, target):
    with pytest.raises(InvalidTransition):
        PIPELINE_RUN_LIFECYCLE.transition(current, target)


@pytest.mark.parametrize("current,target", [
    ("QUEUED", "RUNNING"),
    ("QUEUED", "SKIPPED"),
    ("RUNNING", "COMPLETED"),
    ("RUNNING", "FAILED"),
    ("RUNNING", "SKIPPED"),
])
def test_pipeline_stage_lifecycle_allows_documented_transitions(current, target):
    assert PIPELINE_STAGE_LIFECYCLE.transition(current, target) == target


@pytest.mark.parametrize("current,target", [
    ("QUEUED", "FAILED"),
    ("COMPLETED", "RUNNING"),
    ("SKIPPED", "RUNNING"),
    ("NOT_IMPLEMENTED", "QUEUED"),
    ("NOT_IMPLEMENTED", "RUNNING"),
])
def test_pipeline_stage_lifecycle_rejects_undocumented_transitions(current, target):
    with pytest.raises(InvalidTransition):
        PIPELINE_STAGE_LIFECYCLE.transition(current, target)
