"""Benchmark task fixtures — 4 base Analyst roles. Spec: APEXTR-INFRA-005."""
from app.agents.benchmark.task_fixtures import TASK_FIXTURES

BASE_ANALYST_ROLES = {"news", "tech", "flow", "macro"}


def test_task_fixtures_cover_all_four_base_analyst_roles():
    roles = {task.agent_id for task in TASK_FIXTURES}

    assert roles == BASE_ANALYST_ROLES


def test_task_fixtures_have_unique_case_ids():
    case_ids = [task.case_id for task in TASK_FIXTURES]

    assert len(case_ids) == len(set(case_ids))


def test_task_fixtures_have_non_empty_prompts_and_system_prompts():
    for task in TASK_FIXTURES:
        assert task.prompt.strip()
        assert task.system_prompt.strip()


def test_task_fixture_system_prompts_instruct_json_only_output():
    for task in TASK_FIXTURES:
        assert "json" in task.system_prompt.lower()
