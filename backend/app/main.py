"""Starts the SautiNexa backend: python -m uvicorn app.main:app"""

import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.cloud.sync import CloudSync
from app.config import APP_VERSION, Settings
from app.database import build_engine
from app.presentation.stage import Stages
from app.routers import (
    backups,
    churches,
    cloud,
    health,
    models,
    screen,
    scripture,
    sermons,
    transcripts,
)
from app.scripture.bible import LibraryShelf, load_bibles
from app.speech.engine import SpeechEngine
from app.speech.manager import ModelManager

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None, speech: SpeechEngine | None = None) -> FastAPI:
    settings = settings or Settings()
    engine = build_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            load_bibles(engine, settings.bibles_dir)
        except (SQLAlchemyError, OSError, ValueError, KeyError):
            # Listening still works without them, and the scripture panel says what is missing.
            logger.exception("The Bibles could not be loaded")
        app.state.cloud.start()
        yield
        app.state.cloud.stop()
        engine.dispose()

    app = FastAPI(title="SautiNexa", version=APP_VERSION, lifespan=lifespan)
    app.state.engine = engine
    app.state.library = LibraryShelf(engine)
    app.state.stages = Stages(engine)
    app.state.speech = speech or SpeechEngine(settings)
    # Held while listening, because one computer follows one microphone at a time.
    app.state.listening_lock = threading.Lock()
    app.state.settings = settings
    app.state.models = ModelManager(
        settings.models_dir, app.state.speech.unload, app.state.listening_lock
    )
    app.state.cloud = CloudSync(engine, settings, app.state.stages, app.state.listening_lock)
    # There is no sign-in yet, so only answer requests addressed to this computer.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    app.include_router(health.router)
    app.include_router(churches.router)
    app.include_router(transcripts.router)
    app.include_router(scripture.router)
    app.include_router(screen.router)
    app.include_router(sermons.router)
    app.include_router(backups.router)
    app.include_router(cloud.router)
    app.include_router(models.router)
    return app


app = create_app()
