"""Bull Researcher context gathering — PRD §12.1, Handoff §11.2. Spec:
APEXTR-INFRA-034.

Bull's sole input is the run's own analyst_dir DirectorSynthesis row — no
market-data fetch, no new evidence source (Handoff §11.2: "Bull and Bear
receive approved Analyst synthesis/evidence, not unrestricted cross-agent
chat"). Fails closed (None, no LLM call) if there's no synthesis to argue
from, or the synthesis carries no real evidence — arguing from nothing would
be fabrication (NFR-0001).
"""
import uuid
from datetime import UTC, datetime

import pytest

from app.agents.specialists.bull_researcher import gather_context
from app.pipeline.models import DirectorSynthesis


def _synthesis(key_evidence_ids=("ev-1",), stance="BULLISH", confidence=70):
    now = datetime.now(UTC)
    return DirectorSynthesis(
        id=uuid.uuid4(), run_id=uuid.uuid4(), director_id="analyst_dir",
        stance=stance, confidence=confidence, agreement_pct=100,
        member_contributions=[{"agent_id": "news", "weight_pct": 100, "rating": stance, "confidence": confidence}],
        key_evidence_ids=list(key_evidence_ids), key_conflicts=[], summary="Analyst synthesis summary.",
        created_at=now, updated_at=now,
    )


@pytest.mark.asyncio
async def test_gather_context_returns_none_when_no_analyst_synthesis_exists():
    assert await gather_context(None) is None


@pytest.mark.asyncio
async def test_gather_context_returns_none_when_synthesis_has_no_evidence():
    assert await gather_context(_synthesis(key_evidence_ids=[])) is None


@pytest.mark.asyncio
async def test_gather_context_carries_the_analyst_synthesis_fields_verbatim():
    synthesis = _synthesis(key_evidence_ids=["ev-1", "ev-2"], stance="BULLISH", confidence=80)

    context = await gather_context(synthesis)

    assert context["analyst_stance"] == "BULLISH"
    assert context["analyst_confidence"] == 80
    assert context["analyst_key_evidence_ids"] == ["ev-1", "ev-2"]
    assert context["analyst_summary"] == "Analyst synthesis summary."
    assert context["analyst_member_contributions"] == synthesis.member_contributions
