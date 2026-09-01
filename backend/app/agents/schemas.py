"""Canonical specialist output — PRD §12.1. Spec: APEXTR-INFRA-016.

Reuses the same validation vocabulary already established in
app.agents.benchmark.scoring (VALID_RATINGS/MAX_OUTPUT_SLOTS) rather than
defining a second, potentially-drifting copy.
"""
from typing import Literal

from pydantic import BaseModel, Field

from app.agents.benchmark.scoring import MAX_OUTPUT_SLOTS


class EvidenceItem(BaseModel):
    evidence_id: str
    type: str
    claim: str
    source_timestamp: str


class OutputSlot(BaseModel):
    label: str
    value: str | float


class SpecialistOutput(BaseModel):
    agent_id: str
    symbol: str
    run_id: str
    signal: float = Field(ge=-1, le=1)
    rating: Literal["BULLISH", "BEARISH", "NEUTRAL"]
    confidence: int = Field(ge=0, le=100)
    summary: str
    evidence: list[EvidenceItem] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)
    outputs: list[OutputSlot] = Field(default_factory=list, max_length=MAX_OUTPUT_SLOTS)
    fresh_until: str | None = None


class DirectorLLMOutput(BaseModel):
    """The Director's narrow LLM-facing output contract — PRD §12.2. Spec:
    APEXTR-INFRA-020.

    Distinct from the full DirectorSynthesis DB row: agreement_pct and
    member_contributions are NOT asked of the LLM. Both are exact-sum
    invariants (PRD §11.8) computed deterministically in
    app.agents.directors.analyst_director instead of trusting LLM
    arithmetic.
    """

    stance: Literal["BULLISH", "BEARISH", "NEUTRAL"]
    confidence: int = Field(ge=0, le=100)
    key_evidence_ids: list[str] = Field(default_factory=list)
    key_conflicts: list[str] = Field(default_factory=list)
    summary: str


class CIOLLMOutput(BaseModel):
    """The minimal CIO's narrow LLM-facing output contract — PRD §12.5. Spec:
    APEXTR-INFRA-022.

    Deliberately has no decision/instrument/candidate field: PRD D53 reserves
    an actionable recommendation for a full five-stage committee, which
    Phase 1 never has, so the LLM is never given the authority to propose
    one. Those fields are hardcoded in app.agents.cio.service instead of
    trusted from the model, mirroring DirectorLLMOutput's own
    agreement_pct/member_contributions precedent above.
    """

    thesis: str
    confidence: int = Field(ge=0, le=100)
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    contradicting_evidence_ids: list[str] = Field(default_factory=list)


class RiskDirectorLLMOutput(BaseModel):
    """The Risk Director's narrow LLM-facing output contract — PRD §12.3/
    §17.2. Spec: APEXTR-INFRA-039.

    Deliberately NOT a reuse of DirectorLLMOutput — Risk's vocabulary is a
    gate (APPROVE/APPROVE_WITH_CONDITIONS/VETO), not a directional stance
    (BULLISH/BEARISH/NEUTRAL). agreement_pct/member_contributions are NOT
    asked of the LLM here either, same "narrow contract, deterministic math
    stays outside it" precedent CIOLLMOutput/DirectorLLMOutput both already
    establish — those are computed in app.agents.directors.risk_director via
    the same shared synthesis_helpers the other two Directors use.

    max_position_pct_nav/max_loss_pct_nav/max_contracts are nullable: the
    model may have nothing meaningful to constrain (e.g. on a VETO, there's
    no position to size). dis_before/dis_min_after/var_before_pct_nav/
    var_max_after_pct_nav are NOT fields here at all — those require a real
    portfolio ledger that doesn't exist until Phase 4 (see
    docs/IMPLEMENTATION_PLAN.md's Phase 3 M1 entry), so the LLM is never
    given the authority to state them; RiskEnvelope persists them as
    explicit nulls instead.
    """

    status: Literal["APPROVE", "APPROVE_WITH_CONDITIONS", "VETO"]
    confidence: int = Field(ge=0, le=100)
    max_position_pct_nav: float | None = Field(default=None, ge=0, le=1)
    max_loss_pct_nav: float | None = Field(default=None, ge=0, le=1)
    max_contracts: int | None = Field(default=None, ge=0)
    allowed_strategy_classes: list[str] = Field(default_factory=list)
    prohibited_actions: list[str] = Field(default_factory=list)
    required_exit_conditions: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)
    key_evidence_ids: list[str] = Field(default_factory=list)
    key_conflicts: list[str] = Field(default_factory=list)
    summary: str
