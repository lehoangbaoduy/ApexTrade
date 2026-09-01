from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.agents.router import router as agents_router
from app.auth.router import router as auth_router
from app.config_.router import router as config_router
from app.core.logging import install_httpx_query_param_redaction
from app.cost.router import router as cost_router
from app.db.base import create_engine_and_sessionmaker
from app.market.router import router as market_router
from app.pipeline.router import router as pipeline_router
from app.pipeline.websocket import router as pipeline_websocket_router
from app.risk.router import router as risk_router
from app.watchlist.router import router as watchlist_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    engine, sessionmaker = create_engine_and_sessionmaker()
    app.state.engine = engine
    app.state.sessionmaker = sessionmaker
    try:
        yield
    finally:
        await engine.dispose()


def create_app() -> FastAPI:
    install_httpx_query_param_redaction()
    app = FastAPI(title="ApexTrade API", lifespan=lifespan)

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(agents_router)
    app.include_router(auth_router)
    app.include_router(config_router)
    app.include_router(market_router)
    app.include_router(cost_router)
    app.include_router(pipeline_router)
    app.include_router(pipeline_websocket_router)
    app.include_router(risk_router)
    app.include_router(watchlist_router)

    return app


app = create_app()
