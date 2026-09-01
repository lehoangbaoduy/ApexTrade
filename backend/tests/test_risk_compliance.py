"""Deterministic Compliance check — PRD §17.6. Spec: APEXTR-INFRA-039.

Not an LLM call (PRD §11.8: "cannot be diluted by weight") — a plain
function evaluating four real, currently-checkable hard rules. A rule
FAILURE is a normal, correctly-computed outcome (status stays COMPLETED),
not an agent malfunction — mirrors CIO's own decision="NO_TRADE" not being
treated as a stage failure.
"""
import uuid

import pytest

from app.agents.specialists.registry import QuorumResult
from app.pipeline.ondemand_gate import GateResult
from app.risk.circuit_breaker import BreakerStatus
from app.risk.compliance import run_compliance_check


def _active_breaker():
    return BreakerStatus(status="ACTIVE", reason=None, since=None)


def _halted_breaker():
    return BreakerStatus(status="HALTED", reason="prior Compliance breach", since=None)


def _quorum_met():
    return QuorumResult(required_count=2, valid_count=2, met=True)


def _quorum_unmet():
    return QuorumResult(required_count=2, valid_count=0, met=False)


@pytest.mark.asyncio
async def test_run_compliance_check_passes_when_all_rules_pass(db_session, monkeypatch):
    async def fake_freshness(symbol):
        return GateResult(ok=True)

    monkeypatch.setattr("app.risk.compliance.check_data_freshness", fake_freshness)

    result, agent_run = await run_compliance_check(db_session, uuid.uuid4(), "AAPL", _active_breaker(), _quorum_met())

    assert result.passed is True
    assert agent_run.status == "COMPLETED"
    assert agent_run.agent_id == "compliance"
    assert agent_run.output["passed"] is True


@pytest.mark.asyncio
async def test_run_compliance_check_fails_when_breaker_is_halted(db_session, monkeypatch):
    async def fake_freshness(symbol):
        return GateResult(ok=True)

    monkeypatch.setattr("app.risk.compliance.check_data_freshness", fake_freshness)

    result, agent_run = await run_compliance_check(db_session, uuid.uuid4(), "AAPL", _halted_breaker(), _quorum_met())

    assert result.passed is False
    # Compliance ran successfully and correctly determined a hard-rule
    # failure — that's a real, valid outcome, not an agent malfunction.
    assert agent_run.status == "COMPLETED"
    failed_rules = [r["rule"] for r in result.rules if not r["passed"]]
    assert "circuit_breaker_not_halted" in failed_rules


@pytest.mark.asyncio
async def test_run_compliance_check_fails_when_quorum_not_met(db_session, monkeypatch):
    async def fake_freshness(symbol):
        return GateResult(ok=True)

    monkeypatch.setattr("app.risk.compliance.check_data_freshness", fake_freshness)

    result, agent_run = await run_compliance_check(db_session, uuid.uuid4(), "AAPL", _active_breaker(), _quorum_unmet())

    assert result.passed is False
    failed_rules = [r["rule"] for r in result.rules if not r["passed"]]
    assert "required_quorum" in failed_rules


@pytest.mark.asyncio
async def test_run_compliance_check_fails_when_data_is_stale(db_session, monkeypatch):
    async def fake_freshness(symbol):
        return GateResult(ok=False, reason="market data currently unavailable for AAPL")

    monkeypatch.setattr("app.risk.compliance.check_data_freshness", fake_freshness)

    result, agent_run = await run_compliance_check(db_session, uuid.uuid4(), "AAPL", _active_breaker(), _quorum_met())

    assert result.passed is False
    failed_rules = [r["rule"] for r in result.rules if not r["passed"]]
    assert "data_freshness" in failed_rules


@pytest.mark.asyncio
async def test_run_compliance_check_fails_when_not_paper_trading_only(db_session, monkeypatch):
    async def fake_freshness(symbol):
        return GateResult(ok=True)

    class _FakeOrgConfig:
        paper_trading_only = False

    async def fake_get_org_config(session):
        return _FakeOrgConfig()

    monkeypatch.setattr("app.risk.compliance.check_data_freshness", fake_freshness)
    monkeypatch.setattr("app.risk.compliance.get_or_create_org_config", fake_get_org_config)

    result, agent_run = await run_compliance_check(db_session, uuid.uuid4(), "AAPL", _active_breaker(), _quorum_met())

    assert result.passed is False
    failed_rules = [r["rule"] for r in result.rules if not r["passed"]]
    assert "paper_trading_only" in failed_rules
