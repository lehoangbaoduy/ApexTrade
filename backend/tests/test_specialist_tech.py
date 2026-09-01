"""Tech specialist context gathering — real indicators from Alpaca bars. Spec: APEXTR-INFRA-016."""
import pytest

from app.agents.specialists.tech import gather_context
from app.market.providers.alpaca import BarsResult


def _bars(*closes_ascending, volume=1000):
    return BarsResult(True, [
        {"t": f"2026-07-{i + 1:02d}T00:00:00Z", "o": c, "h": c, "l": c, "c": c, "v": volume}
        for i, c in enumerate(closes_ascending)
    ])


@pytest.mark.asyncio
async def test_gather_context_returns_none_when_bars_are_degraded(monkeypatch):
    async def fake_get_bars(symbol, limit=25):
        return BarsResult(False, None, "Alpaca bars request failed: ConnectError")

    monkeypatch.setattr("app.agents.specialists.tech.get_bars", fake_get_bars)

    result = await gather_context("AAPL")

    assert result is None


@pytest.mark.asyncio
async def test_gather_context_returns_none_with_fewer_than_21_bars(monkeypatch):
    async def fake_get_bars(symbol, limit=25):
        return _bars(*[100.0 + i for i in range(10)])

    monkeypatch.setattr("app.agents.specialists.tech.get_bars", fake_get_bars)

    result = await gather_context("AAPL")

    assert result is None


@pytest.mark.asyncio
async def test_gather_context_computes_real_indicators_from_21_bars(monkeypatch):
    # 21 ascending closes, all 100.0 except the last which jumps to 121.0 —
    # makes pct_change_1d, sma_20, and price_vs_sma_20 easy to hand-verify.
    closes = [100.0] * 20 + [121.0]

    async def fake_get_bars(symbol, limit=25):
        return _bars(*closes, volume=500)

    monkeypatch.setattr("app.agents.specialists.tech.get_bars", fake_get_bars)

    result = await gather_context("AAPL")

    assert result is not None
    features = result["technical_features"]
    assert features["pct_change_1d"] == pytest.approx(21.0)
    assert features["sma_20"] == pytest.approx(100.0)
    assert features["price_vs_sma_20"] == "above"
    assert features["relative_volume"] == pytest.approx(1.0)


@pytest.mark.asyncio
async def test_gather_context_sorts_bars_by_timestamp_before_computing(monkeypatch):
    ascending_closes = [100.0] * 20 + [110.0]
    bars_ascending = _bars(*ascending_closes).bars

    async def fake_get_bars(symbol, limit=25):
        return BarsResult(True, list(reversed(bars_ascending)))

    monkeypatch.setattr("app.agents.specialists.tech.get_bars", fake_get_bars)

    result = await gather_context("AAPL")

    assert result["technical_features"]["pct_change_1d"] == pytest.approx(10.0)


@pytest.mark.asyncio
async def test_gather_context_flags_price_below_sma(monkeypatch):
    closes = [100.0] * 20 + [80.0]

    async def fake_get_bars(symbol, limit=25):
        return _bars(*closes)

    monkeypatch.setattr("app.agents.specialists.tech.get_bars", fake_get_bars)

    result = await gather_context("AAPL")

    assert result["technical_features"]["price_vs_sma_20"] == "below"
