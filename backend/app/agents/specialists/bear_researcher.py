"""Bear Researcher context gathering. Spec: APEXTR-INFRA-034.

Mirrors bull_researcher.py exactly — Bear reads the same analyst_dir
DirectorSynthesis row as Bull (Handoff §11.2); the adversarial framing lives
in the prompt, not in a different data source.
"""
from typing import Any

from app.pipeline.models import DirectorSynthesis


async def gather_context(analyst_synthesis: DirectorSynthesis | None) -> dict[str, Any] | None:
    if analyst_synthesis is None or not analyst_synthesis.key_evidence_ids:
        return None

    return {
        "analyst_stance": analyst_synthesis.stance,
        "analyst_confidence": analyst_synthesis.confidence,
        "analyst_summary": analyst_synthesis.summary,
        "analyst_key_evidence_ids": analyst_synthesis.key_evidence_ids,
        "analyst_member_contributions": analyst_synthesis.member_contributions,
    }
