"""Options chain builder — PRD §13.6/§13.7. Spec: APEXTR-INFRA-047.

Alpaca contracts+quotes are primary; Greeks/theoretical_pop are always
backend-computed via Black-Scholes (confirmed live this session: Alpaca
returns no Greeks/IV in either endpoint). Badge is INDICATIVE_OPTIONS when
a real Alpaca quote exists for a contract, THEORETICAL when the price
itself also has to be synthesized (no real quote available). The real
FRED short-term rate (DGS3MO) is a hard dependency for the whole chain —
if it can't be read, the chain honestly degrades rather than guessing a
rate (NFR-0001).
"""
from unittest.mock import AsyncMock, patch

import pytest

from app.market.providers.alpaca import OptionContractsResult, OptionSnapshotsResult
from app.market.providers.fred import SeriesObservationsResult
from app.pricing.options import build_option_chain


def _contracts(*, symbol="AAPL260918C00190000", strike="190", right="call", expiration="2026-09-18"):
    return OptionContractsResult(True, [
        {"symbol": symbol, "strike_price": strike, "expiration_date": expiration, "type": right, "underlying_symbol": "AAPL"},
    ])


@pytest.mark.asyncio
async def test_contract_with_real_quote_is_badged_indicative():
    with patch("app.pricing.options.get_option_contracts", new=AsyncMock(return_value=_contracts())), \
         patch("app.pricing.options.get_option_snapshots", new=AsyncMock(return_value=OptionSnapshotsResult(
             True, {"AAPL260918C00190000": {"latestQuote": {"bp": 5.00, "ap": 5.20}}},
         ))), \
         patch("app.pricing.options.get_series_observations", new=AsyncMock(return_value=SeriesObservationsResult(
             True, [{"date": "2026-08-20", "value": "5.25"}],
         ))):
        result = await build_option_chain("AAPL", spot=190.0, today="2026-08-27")

    assert result.ok is True
    quote = result.contracts[0]
    assert quote["badge"] == "INDICATIVE_OPTIONS"
    assert quote["price"] == pytest.approx(5.10)  # mid of 5.00/5.20
    assert quote["right"] == "CALL"
    assert "delta" in quote and "theoretical_pop" in quote


@pytest.mark.asyncio
async def test_contract_without_real_quote_is_badged_theoretical():
    with patch("app.pricing.options.get_option_contracts", new=AsyncMock(return_value=_contracts())), \
         patch("app.pricing.options.get_option_snapshots", new=AsyncMock(return_value=OptionSnapshotsResult(True, {}))), \
         patch("app.pricing.options.get_series_observations", new=AsyncMock(return_value=SeriesObservationsResult(
             True, [{"date": "2026-08-20", "value": "5.25"}],
         ))):
        result = await build_option_chain("AAPL", spot=190.0, today="2026-08-27")

    assert result.ok is True
    quote = result.contracts[0]
    assert quote["badge"] == "THEORETICAL"
    assert quote["price"] > 0


@pytest.mark.asyncio
async def test_chain_degrades_when_fred_rate_unavailable():
    with patch("app.pricing.options.get_option_contracts", new=AsyncMock(return_value=_contracts())), \
         patch("app.pricing.options.get_option_snapshots", new=AsyncMock(return_value=OptionSnapshotsResult(True, {}))), \
         patch("app.pricing.options.get_series_observations", new=AsyncMock(return_value=SeriesObservationsResult(
             False, None, "FRED API key not configured",
         ))):
        result = await build_option_chain("AAPL", spot=190.0, today="2026-08-27")

    assert result.ok is False
    assert result.contracts is None
    assert result.degraded_reason is not None


@pytest.mark.asyncio
async def test_chain_degrades_when_alpaca_contracts_unavailable():
    from app.market.providers.alpaca import OptionContractsResult as OCR

    with patch("app.pricing.options.get_option_contracts", new=AsyncMock(return_value=OCR(False, None, "no creds"))):
        result = await build_option_chain("AAPL", spot=190.0, today="2026-08-27")

    assert result.ok is False
    assert result.contracts is None


@pytest.mark.asyncio
async def test_fred_observation_marked_missing_falls_back_to_latest_real_value():
    with patch("app.pricing.options.get_option_contracts", new=AsyncMock(return_value=_contracts())), \
         patch("app.pricing.options.get_option_snapshots", new=AsyncMock(return_value=OptionSnapshotsResult(True, {}))), \
         patch("app.pricing.options.get_series_observations", new=AsyncMock(return_value=SeriesObservationsResult(
             True, [{"date": "2026-08-19", "value": "5.10"}, {"date": "2026-08-20", "value": "."}],
         ))):
        result = await build_option_chain("AAPL", spot=190.0, today="2026-08-27")

    assert result.ok is True
