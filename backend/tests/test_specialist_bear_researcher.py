"""Bear Researcher context gathering — mirrors test_specialist_bull_researcher.py.
Spec: APEXTR-INFRA-034. Bear reads the exact same analyst_dir synthesis as
Bull (Handoff §11.2) — the adversarial framing lives in the prompt, not in a
different data source."""
import uuid
from datetime import UTC, datetime

import pytest

from app.agents.specialists.bear_researcher import gather_context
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
    synthesis = _synthesis(key_evidence_ids=["ev-1"], stance="BEARISH", confidence=65)

    context = await gather_context(synthesis)

    assert context["analyst_stance"] == "BEARISH"
    assert context["analyst_confidence"] == 65
    assert context["analyst_key_evidence_ids"] == ["ev-1"]
