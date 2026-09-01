"""Pipeline WebSocket run-status stream — Engineering Handoff §7.2. Spec: APEXTR-INFRA-011."""
import uuid
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, WebSocketException, status
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.auth.dependencies import get_current_user_ws
from app.auth.models import User
from app.db.base import get_sessionmaker
from app.pipeline.service import get_run

router = APIRouter()

# RFC 6455 §7.4.2 reserves 4000-4999 for private/application use — distinct
# from the standard 1008 policy-violation code used for auth failures below.
WS_CLOSE_RUN_NOT_FOUND = 4404


def _origin_is_mismatched(websocket: WebSocket) -> bool:
    """Defense-in-depth against cross-site WebSocket hijacking (WS
    handshakes aren't subject to CORS). A missing Origin header (common for
    non-browser/test clients) has nothing to compare, so it's allowed —
    identity is already verified by get_current_user_ws regardless."""
    origin = websocket.headers.get("origin")
    if not origin:
        return False
    return urlsplit(origin).netloc != websocket.url.netloc


@router.websocket("/ws/pipeline/{run_id}")
async def pipeline_websocket(
    websocket: WebSocket,
    run_id: uuid.UUID,
    user: User = Depends(get_current_user_ws),
    sessionmaker: async_sessionmaker[AsyncSession] = Depends(get_sessionmaker),
) -> None:
    if _origin_is_mismatched(websocket):
        raise WebSocketException(code=status.WS_1008_POLICY_VIOLATION, reason="Origin mismatch")

    async with sessionmaker() as session:
        detail = await get_run(session, run_id)
    if detail is None:
        raise WebSocketException(code=WS_CLOSE_RUN_NOT_FOUND, reason="run not found")

    await websocket.accept()
    # No event source exists yet this phase (M3 only creates QUEUED runs and
    # stage rows that never move on their own) — this holds the connection
    # open, proving the identity-check/route-existence path only.
    # GET /api/pipeline/runs/{run_id} remains authoritative regardless
    # (Engineering Handoff §7.2 line 508): real event delivery arrives with
    # M4/M5, once the pipeline has actual events to publish.
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
