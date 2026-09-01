"""CIO prompt staleness guard — NFR-0001 adjacent. Spec: APEXTR-INFRA-041.

Regression test for a self-caught bug: cio.py's SYSTEM_PROMPT was written in
Phase 2 when CIO_REVIEW only ever saw analyst_dir/research_dir syntheses, and
told the LLM this is a partial committee review with "Risk Approval ... have
NOT run" -- instructing it to say "Risk/Trading review has not yet run." As
of Phase 3 M3/M4, risk_dir's DirectorSynthesis genuinely runs and completes
before CIO_REVIEW, and cio/service.py now passes all three syntheses
(including risk_dir) into director_syntheses. A stale system prompt telling
the LLM to assert something now false is a fabrication risk even though the
LLM itself isn't the one inventing the claim.
"""
from app.agents.prompts.cio import PROMPT_VERSION, SYSTEM_PROMPT


def test_system_prompt_mentions_risk_dir_as_a_director_syntheses_key():
    assert "risk_dir" in SYSTEM_PROMPT


def test_system_prompt_does_not_claim_risk_approval_has_not_run():
    lowered = SYSTEM_PROMPT.lower()
    assert "risk approval" not in lowered or "have not run" not in lowered
    assert "risk/trading review has not yet run" not in lowered


def test_prompt_version_bumped_for_the_staleness_fix():
    assert PROMPT_VERSION == 3
