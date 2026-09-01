"""Position Risk specialist context gathering — real Alpaca bars read
through a risk lens. Spec: APEXTR-INFRA-038."""
import pytest

from app.agents.specialists.pos_risk import gather_context
from app.market.providers.alpaca import BarsResult


def _bars(*closes_ascending, high_low_pad=0.0, volume=1000):
    return BarsResult(True, [
        {
            "t": f"2026-07-{i + 1:02d}T00:00:00Z", "o": c,
            "h": c + high_low_pad, "l": c - high_low_pad, "c": c, "v": volume,
        }
        for i, c in enumerate(closes_ascending)
    ])


@pytest.mark.asyncio
async def test_gather_context_returns_none_when_bars_are_degraded(monkeypatch):
    async def fake_get_bars(symbol, limit=25):
        return BarsResult(False, None, "Alpaca bars request failed: ConnectError")

    monkeypatch.setattr("app.agents.specialists.pos_risk.get_bars", fake_get_bars)

    result = await gather_context("AAPL")

    assert result is None


@pytest.mark.asyncio
async def test_gather_context_returns_none_with_fewer_than_21_bars(monkeypatch):
    async def fake_get_bars(symbol, limit=25):
        return _bars(*[100.0 + i for i in range(10)])

    monkeypatch.setattr("app.agents.specialists.pos_risk.get_bars", fake_get_bars)

    result = await gather_context("AAPL")

    assert result is None


@pytest.mark.asyncio
async def test_gather_context_returns_none_volatility_when_window_is_shortened_by_a_zero_close(monkeypatch):
    # realized_volatility_pct_20d claims to be a 20-session figure — if a
    # zero/falsy close mid-window silently drops a return pair, the stdev
    # would be computed over fewer than 20 returns while still carrying
    # the "20d" label, misleading the model about the signal's time
    # horizon. Flagged MEDIUM by code review: must fail closed (None)
    # rather than silently shrink the window.
    closes = [100.0] * 5 + [0.0] + [100.0] * 14 + [110.0]  # 21 closes, one zero mid-window

    async def fake_get_bars(symbol, limit=25):
        return _bars(*closes, volume=500)

    monkeypatch.setattr("app.agents.specialists.pos_risk.get_bars", fake_get_bars)

    result = await gather_context("AAPL")

    assert result is not None
    assert result["position_risk_features"]["realized_volatility_pct_20d"] is None


@pytest.mark.asyncio
async def test_gather_context_computes_real_risk_features_from_21_bars(monkeypatch):
    # 20 flat closes at 100.0 (zero realized volatility over that stretch)
    # then a final bar that moves and has a real intraday range/volume spike
    # — easy to hand-verify.
    closes = [100.0] * 20 + [110.0]

    async def fake_get_bars(symbol, limit=25):
        return _bars(*closes, high_low_pad=2.0, volume=500)

    monkeypatch.setattr("app.agents.specialists.pos_risk.get_bars", fake_get_bars)

    result = await gather_context("AAPL")

    assert result is not None
    features = result["position_risk_features"]
    assert features["realized_volatility_pct_20d"] > 0
    assert features["day_range_pct"] == pytest.approx(4 / 110 * 100, rel=1e-3)
    assert features["relative_volume"] == pytest.approx(1.0)
    assert result["position_risk_evidence_ids"] == ["alpaca:bars"]
