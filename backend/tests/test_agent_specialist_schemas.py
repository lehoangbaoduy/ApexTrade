"""SpecialistOutput schema — PRD §12.1. Spec: APEXTR-INFRA-016."""
import pytest
from pydantic import ValidationError

from app.agents.schemas import SpecialistOutput


def _valid_kwargs(**overrides):
    defaults = {
        "agent_id": "tech",
        "symbol": "NVDA",
        "run_id": "11111111-1111-1111-1111-111111111111",
        "signal": 0.62,
        "rating": "BULLISH",
        "confidence": 78,
        "summary": "Price above 20-day SMA with rising relative volume.",
    }
    defaults.update(overrides)
    return defaults


def test_valid_output_round_trips():
    output = SpecialistOutput(**_valid_kwargs())
    assert output.agent_id == "tech"
    assert output.evidence == []
    assert output.outputs == []
    assert output.contradictions == []
    assert output.fresh_until is None


def test_signal_above_one_is_rejected():
    with pytest.raises(ValidationError):
        SpecialistOutput(**_valid_kwargs(signal=1.5))


def test_signal_below_negative_one_is_rejected():
    with pytest.raises(ValidationError):
        SpecialistOutput(**_valid_kwargs(signal=-1.5))


def test_confidence_above_100_is_rejected():
    with pytest.raises(ValidationError):
        SpecialistOutput(**_valid_kwargs(confidence=101))


def test_confidence_below_zero_is_rejected():
    with pytest.raises(ValidationError):
        SpecialistOutput(**_valid_kwargs(confidence=-1))


def test_invalid_rating_is_rejected():
    with pytest.raises(ValidationError):
        SpecialistOutput(**_valid_kwargs(rating="VERY_BULLISH"))


def test_more_than_four_output_slots_is_rejected():
    outputs = [{"label": f"L{i}", "value": i} for i in range(5)]
    with pytest.raises(ValidationError):
        SpecialistOutput(**_valid_kwargs(outputs=outputs))


def test_exactly_four_output_slots_is_accepted():
    outputs = [{"label": f"L{i}", "value": i} for i in range(4)]
    output = SpecialistOutput(**_valid_kwargs(outputs=outputs))
    assert len(output.outputs) == 4


def test_evidence_items_round_trip():
    evidence = [{"evidence_id": "e1", "type": "technical", "claim": "Above SMA", "source_timestamp": "2026-08-24T00:00:00Z"}]
    output = SpecialistOutput(**_valid_kwargs(evidence=evidence))
    assert output.evidence[0].claim == "Above SMA"
