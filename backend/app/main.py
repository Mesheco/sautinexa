"""Starts the SautiNexa backend: python -m uvicorn app.main:app"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.config import APP_VERSION, Settings
from app.database import build_engine
from app.routers import churches, health


def create_app(settings: Settings | None = None) -> FastAPI:
    engine = build_engine((settings or Settings()).database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    app = FastAPI(title="SautiNexa", version=APP_VERSION, lifespan=lifespan)
    app.state.engine = engine
    # There is no sign-in yet, so only answer requests addressed to this computer.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    app.include_router(health.router)
    app.include_router(churches.router)
    return app


app = create_app()
