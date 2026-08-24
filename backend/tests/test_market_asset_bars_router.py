from datetime import UTC, datetime

import pytest

from app.auth.models import User
from app.auth.security import hash_password
from app.market.providers.alpaca import AssetLookupResult, BarsResult


async def _make_user_and_login(client, db_session, email="market-lookup-user@example.com"):
    user = User(email=email, password_hash=hash_password("a-long-enough-password"), created_at=datetime.now(UTC))
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    login = await client.post("/api/auth/login", json={"email": email, "password": "a-long-enough-password"})
    return user, login.json()["access_token"]


@pytest.mark.asyncio
async def test_get_asset_lookup_requires_auth(client, db_session):
    response = await client.get("/api/market/assets/AAPL")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_bars_requires_auth(client, db_session):
    response = await client.get("/api/market/bars/AAPL")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_asset_lookup_returns_real_eligible_equity(client, db_session, monkeypatch):
    _, token = await _make_user_and_login(client, db_session)

    async def fake_get_asset(symbol):
        assert symbol == "AAPL"
        return AssetLookupResult(True, "us_equity", True)

    monkeypatch.setattr("app.market.service.get_asset", fake_get_asset)

    response = await client.get("/api/market/assets/AAPL", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["eligible"] is True
    assert body["source"] == "alpaca"
    assert body["asset_class"] == "us_equity"


@pytest.mark.asyncio
async def test_asset_lookup_rejects_crypto_symbol(client, db_session, monkeypatch):
    _, token = await _make_user_and_login(client, db_session)

    async def fake_get_asset(symbol):
        return AssetLookupResult(True, "crypto", True)

    monkeypatch.setattr("app.market.service.get_asset", fake_get_asset)

    response = await client.get("/api/market/assets/BTCUSD", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["eligible"] is False


@pytest.mark.asyncio
async def test_asset_lookup_rejects_vix_symbol(client, db_session, monkeypatch):
    _, token = await _make_user_and_login(client, db_session)

    async def fake_get_asset(symbol):
        return AssetLookupResult(True, "us_equity", True)

    monkeypatch.setattr("app.market.service.get_asset", fake_get_asset)

    response = await client.get("/api/market/assets/VXX", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["eligible"] is False
    assert "volatility" in body["reason"].lower()


@pytest.mark.asyncio
async def test_asset_lookup_honest_unavailable_when_provider_down(client, db_session, monkeypatch):
    _, token = await _make_user_and_login(client, db_session)

    async def fake_get_asset(symbol):
        return AssetLookupResult(False, None, None, "Alpaca asset lookup request failed: ConnectTimeout")

    monkeypatch.setattr("app.market.service.get_asset", fake_get_asset)

    response = await client.get("/api/market/assets/AAPL", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["eligible"] is False
    assert body["source"] == "unavailable"
    assert body["asset_class"] is None
    assert "ConnectTimeout" not in body["reason"]


@pytest.mark.asyncio
async def test_asset_lookup_rejects_traversal_attempt_before_calling_provider(client, db_session, monkeypatch):
    # Security review regression: an unvalidated symbol path parameter would
    # be interpolated directly into the outbound Alpaca URL, letting a
    # crafted value like "AAPL/../../v2/orders" traverse to a different
    # upstream endpoint. Starlette's single-segment {symbol} route converter
    # decodes "%2F" back to "/" before matching, so this payload doesn't even
    # match the route (404) — the request never reaches the handler, let
    # alone the provider adapter.
    _, token = await _make_user_and_login(client, db_session)

    called = {"n": 0}

    async def fake_get_asset(symbol):
        called["n"] += 1
        return AssetLookupResult(True, "us_equity", True)

    monkeypatch.setattr("app.market.service.get_asset", fake_get_asset)

    response = await client.get(
        "/api/market/assets/AAPL%2F..%2F..%2Fv2%2Forders", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 404
    assert called["n"] == 0


@pytest.mark.asyncio
async def test_asset_lookup_rejects_malformed_single_segment_symbol(client, db_session, monkeypatch):
    # Defense-in-depth layer below route matching: a value that stays within
    # a single path segment (so it does reach this route) but isn't a valid
    # ticker shape must still be rejected by the Path pattern validation
    # before the provider adapter is ever called.
    _, token = await _make_user_and_login(client, db_session)

    called = {"n": 0}

    async def fake_get_asset(symbol):
        called["n"] += 1
        return AssetLookupResult(True, "us_equity", True)

    monkeypatch.setattr("app.market.service.get_asset", fake_get_asset)

    response = await client.get("/api/market/assets/NOTASYMBOL123", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 422
    assert called["n"] == 0


@pytest.mark.asyncio
async def test_bars_returns_real_data_for_eligible_symbol(client, db_session, monkeypatch):
    _, token = await _make_user_and_login(client, db_session)

    async def fake_get_asset(symbol):
        return AssetLookupResult(True, "us_equity", True)

    async def fake_get_bars(symbol, timeframe="1Day", limit=100):
        return BarsResult(True, [{"t": "2026-08-21T00:00:00Z", "o": 1, "h": 2, "l": 0.5, "c": 1.5, "v": 100}])

    monkeypatch.setattr("app.market.service.get_asset", fake_get_asset)
    monkeypatch.setattr("app.market.router.get_bars", fake_get_bars)

    response = await client.get("/api/market/bars/AAPL", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["eligible"] is True
    assert body["source"] == "alpaca"
    assert len(body["bars"]) == 1
    assert body["bars"][0]["c"] == 1.5


@pytest.mark.asyncio
async def test_bars_never_fetched_for_ineligible_symbol(client, db_session, monkeypatch):
    _, token = await _make_user_and_login(client, db_session)

    async def fake_get_asset(symbol):
        return AssetLookupResult(True, "crypto", True)

    called_bars = {"called": False}

    async def fake_get_bars(symbol, timeframe="1Day", limit=100):
        called_bars["called"] = True
        return BarsResult(True, [])

    monkeypatch.setattr("app.market.service.get_asset", fake_get_asset)
    monkeypatch.setattr("app.market.router.get_bars", fake_get_bars)

    response = await client.get("/api/market/bars/BTCUSD", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["eligible"] is False
    assert body["bars"] is None
    assert called_bars["called"] is False


@pytest.mark.asyncio
async def test_bars_honest_unavailable_when_bars_provider_down_generic_reason(client, db_session, monkeypatch):
    _, token = await _make_user_and_login(client, db_session)

    async def fake_get_asset(symbol):
        return AssetLookupResult(True, "us_equity", True)

    async def fake_get_bars(symbol, timeframe="1Day", limit=100):
        return BarsResult(False, None, "Alpaca bars request failed: ConnectTimeout")

    monkeypatch.setattr("app.market.service.get_asset", fake_get_asset)
    monkeypatch.setattr("app.market.router.get_bars", fake_get_bars)

    response = await client.get("/api/market/bars/AAPL", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["eligible"] is False
    assert body["source"] == "unavailable"
    assert body["bars"] is None
    assert "ConnectTimeout" not in body["reason"]


@pytest.mark.asyncio
async def test_bars_rejects_traversal_attempt_before_calling_provider(client, db_session, monkeypatch):
    _, token = await _make_user_and_login(client, db_session)

    called = {"n": 0}

    async def fake_get_asset(symbol):
        called["n"] += 1
        return AssetLookupResult(True, "us_equity", True)

    monkeypatch.setattr("app.market.service.get_asset", fake_get_asset)

    response = await client.get(
        "/api/market/bars/AAPL%2F..%2F..%2Fv2%2Forders", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 404
    assert called["n"] == 0


@pytest.mark.asyncio
async def test_bars_rejects_malformed_single_segment_symbol(client, db_session, monkeypatch):
    _, token = await _make_user_and_login(client, db_session)

    called = {"n": 0}

    async def fake_get_asset(symbol):
        called["n"] += 1
        return AssetLookupResult(True, "us_equity", True)

    monkeypatch.setattr("app.market.service.get_asset", fake_get_asset)

    response = await client.get("/api/market/bars/NOTASYMBOL123", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 422
    assert called["n"] == 0
