"""Flow specialist context gathering — real options metrics computed from
the Tradier sandbox adapter. Spec: APEXTR-INFRA-017.

flow stays PAUSED in specialists/registry.py (see FLOW_PAUSED_REASON) — this
module is built and tested but not yet wired into specialists/service.py's
active dispatch.
"""
import pytest

from app.agents.specialists.flow import gather_context
from app.market.providers.tradier import OptionsChainResult


def _contract(option_type, volume, open_interest, strike=100.0, symbol="AAPL260101C00100000",
              expiration_date="2026-01-01"):
    return {
        "symbol": symbol, "option_type": option_type, "strike": strike,
        "expiration_date": expiration_date, "volume": volume, "open_interest": open_interest,
    }


@pytest.mark.asyncio
async def test_gather_context_returns_none_when_chain_is_degraded(monkeypatch):
    async def fake_get_options_chain(symbol):
        return OptionsChainResult(False, None, "Tradier API credentials not configured")

    monkeypatch.setattr("app.agents.specialists.flow.get_options_chain", fake_get_options_chain)

    result = await gather_context("AAPL")

    assert result is None


@pytest.mark.asyncio
async def test_gather_context_returns_none_when_chain_has_zero_contracts(monkeypatch):
    async def fake_get_options_chain(symbol):
        return OptionsChainResult(True, [])

    monkeypatch.setattr("app.agents.specialists.flow.get_options_chain", fake_get_options_chain)

    result = await gather_context("AAPL")

    assert result is None


@pytest.mark.asyncio
async def test_gather_context_computes_put_call_ratio_and_open_interest(monkeypatch):
    contracts = [
        _contract("call", volume=100, open_interest=500),
        _contract("call", volume=50, open_interest=200),
        _contract("put", volume=300, open_interest=900),
    ]

    async def fake_get_options_chain(symbol):
        return OptionsChainResult(True, contracts)

    monkeypatch.setattr("app.agents.specialists.flow.get_options_chain", fake_get_options_chain)

    result = await gather_context("AAPL")

    assert result is not None
    metrics = result["flow_metrics"]
    assert metrics["put_call_volume_ratio"] == pytest.approx(300 / 150)
    assert metrics["total_open_interest"] == 1600


@pytest.mark.asyncio
async def test_gather_context_identifies_highest_volume_contract(monkeypatch):
    contracts = [
        _contract("call", volume=10, open_interest=50, symbol="LOW"),
        _contract("put", volume=999, open_interest=200, symbol="HIGH"),
    ]

    async def fake_get_options_chain(symbol):
        return OptionsChainResult(True, contracts)

    monkeypatch.setattr("app.agents.specialists.flow.get_options_chain", fake_get_options_chain)

    result = await gather_context("AAPL")

    highest = result["flow_metrics"]["highest_volume_contract"]
    assert highest["symbol"] == "HIGH"
    assert highest["volume"] == 999


@pytest.mark.asyncio
async def test_gather_context_guards_against_zero_call_volume(monkeypatch):
    contracts = [_contract("put", volume=100, open_interest=500)]

    async def fake_get_options_chain(symbol):
        return OptionsChainResult(True, contracts)

    monkeypatch.setattr("app.agents.specialists.flow.get_options_chain", fake_get_options_chain)

    result = await gather_context("AAPL")

    assert result["flow_metrics"]["put_call_volume_ratio"] is None
