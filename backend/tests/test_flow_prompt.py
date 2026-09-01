"""Flow specialist prompt content guard — NFR-0001. Spec: APEXTR-INFRA-017.

Regression test for a code-review finding: the prompt must not claim data is
"real-time" when the underlying Tradier sandbox feed is 15-minute delayed —
claiming freshness the data doesn't have is itself a fabrication.
"""
from app.agents.prompts.flow import SYSTEM_PROMPT


def test_system_prompt_does_not_claim_real_time_data():
    assert "real-time" not in SYSTEM_PROMPT.lower()


def test_system_prompt_discloses_the_15_minute_data_delay():
    assert "15-minute delayed" in SYSTEM_PROMPT
