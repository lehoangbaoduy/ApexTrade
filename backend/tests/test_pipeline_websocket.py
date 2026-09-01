"""Pipeline WebSocket run-status stream — Engineering Handoff §7.2. Spec: APEXTR-INFRA-011.

Drives the ASGI `websocket` scope directly (no starlette.testclient.TestClient):
TestClient runs the app in a separate thread with its own event loop via an
anyio portal, which crashes any asyncpg connection created on the test's own
event loop (e.g. db_session) with "attached to a different loop". Driving the
raw ASGI protocol keeps everything on this test's own event loop, matching
how the httpx-based `client` fixture already avoids the same problem for
plain HTTP via ASGITransport (which has no websocket support at all).
"""
import asyncio
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime

import pytest

from app.auth.models import User
from app.auth.security import hash_password
from app.auth.tokens import create_access_token
from app.db.base import get_sessionmaker
from app.main import create_app
from app.pipeline.service import create_run


class _NoCloseSessionContext:
    """Hands back the test's already-open db_session without ever closing
    it — every caller in a test must see the same in-progress transaction."""

    def __init__(self, session):
        self._session = session

    async def __aenter__(self):
        return self._session

    async def __aexit__(self, *exc_info):
        return False


def _make_app(db_session):
    app = create_app()
    app.dependency_overrides[get_sessionmaker] = lambda: (lambda: _NoCloseSessionContext(db_session))
    return app


@asynccontextmanager
async def _connect_ws(app, path: str, headers: dict[str, str] | None = None):
    if "?" in path:
        raw_path, query_string = path.split("?", 1)
    else:
        raw_path, query_string = path, ""

    to_app: asyncio.Queue = asyncio.Queue()
    from_app: asyncio.Queue = asyncio.Queue()
    scope = {
        "type": "websocket",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "path": raw_path,
        "raw_path": raw_path.encode(),
        "query_string": query_string.encode(),
        "headers": [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()],
        "client": ("testclient", 123),
        "server": ("testserver", 80),
        "scheme": "ws",
        "subprotocols": [],
        "state": {},
    }

    async def receive():
        return await to_app.get()

    async def send(message):
        await from_app.put(message)

    await to_app.put({"type": "websocket.connect"})
    task = asyncio.create_task(app(scope, receive, send))
    # A bare from_app.get() would hang forever (never fail) if the handler
    # raised something other than WebSocketException before sending any
    # message — bound it so a real bug surfaces as a failure, not a stall.
    first = await asyncio.wait_for(from_app.get(), timeout=5.0)
    try:
        yield first
    finally:
        if not task.done():
            await to_app.put({"type": "websocket.disconnect", "code": 1000})
        await task


async def _make_user(db_session, email="pipeline-ws-user@example.com"):
    user = User(email=email, password_hash=hash_password("a-long-enough-password"), created_at=datetime.now(UTC))
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.mark.asyncio
async def test_websocket_rejects_a_connection_with_no_token(db_session):
    app = _make_app(db_session)

    async with _connect_ws(app, f"/ws/pipeline/{uuid.uuid4()}") as first:
        assert first["type"] == "websocket.close"
        assert first["code"] == 1008


@pytest.mark.asyncio
async def test_websocket_rejects_an_invalid_token(db_session):
    app = _make_app(db_session)

    async with _connect_ws(app, f"/ws/pipeline/{uuid.uuid4()}?token=not-a-real-token") as first:
        assert first["type"] == "websocket.close"
        assert first["code"] == 1008


@pytest.mark.asyncio
async def test_websocket_rejects_an_unknown_run(db_session):
    user = await _make_user(db_session)
    token = create_access_token(str(user.id))
    app = _make_app(db_session)

    async with _connect_ws(app, f"/ws/pipeline/{uuid.uuid4()}?token={token}") as first:
        assert first["type"] == "websocket.close"
        assert first["code"] == 4404


@pytest.mark.asyncio
async def test_websocket_accepts_a_valid_connection_for_an_existing_run(db_session):
    user = await _make_user(db_session)
    token = create_access_token(str(user.id))
    run = await create_run(db_session, symbol="AAPL", source="manual")
    app = _make_app(db_session)

    async with _connect_ws(app, f"/ws/pipeline/{run.id}?token={token}") as first:
        assert first["type"] == "websocket.accept"


@pytest.mark.asyncio
async def test_websocket_rejects_a_mismatched_origin(db_session):
    user = await _make_user(db_session)
    token = create_access_token(str(user.id))
    run = await create_run(db_session, symbol="AAPL", source="manual")
    app = _make_app(db_session)

    async with _connect_ws(
        app, f"/ws/pipeline/{run.id}?token={token}", headers={"origin": "https://evil.example.com", "host": "testserver"}
    ) as first:
        assert first["type"] == "websocket.close"
        assert first["code"] == 1008
