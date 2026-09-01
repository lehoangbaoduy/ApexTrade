"""Bull Researcher context gathering. Spec: APEXTR-INFRA-034.

Per Handoff §11.2 ("Bull and Bear receive approved Analyst synthesis/
evidence, not unrestricted cross-agent chat"), Bull's sole input is the run's
own analyst_dir DirectorSynthesis row — no market-data fetch, no new
evidence source. Fails closed (None) if there's no synthesis to argue from,
or the synthesis carries no real evidence — constructing a bull case from
nothing would be fabrication (NFR-0001).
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
