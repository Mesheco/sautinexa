"""Starts the SautiNexa backend: python -m uvicorn app.main:app"""

import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.access.accounts import Invitations, Tries
from app.access.door import Door, HostCheck
from app.access.rules import guard
from app.backup import database_file
from app.cloud.sync import CloudSync
from app.config import APP_VERSION, Settings
from app.database import build_engine
from app.presentation.stage import Stages
from app.routers import (
    access,
    backups,
    churches,
    cloud,
    desk,
    health,
    lessons,
    models,
    pilot,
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
        try:
            with Session(engine) as session:
                wanted = access.should_be_open(session)
        except SQLAlchemyError:
            wanted = False  # the health page explains what is wrong with the database
        if wanted:
            app.state.door.open()
        yield
        app.state.door.close()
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
    app.state.tries = Tries()
    app.state.invitations = Invitations()
    app.state.door = Door(
        app,
        settings.dashboard_dir,
        database_file(settings).parent / "wifi-certificate.pem",
        settings.network_port,
    )
    app.add_middleware(HostCheck, allowed_hosts=["127.0.0.1", "localhost"])
    # The guard looks up each address in app/access/rules.py. No router is added without it.
    for part in (
        health,
        access,
        churches,
        transcripts,
        scripture,
        screen,
        sermons,
        lessons,
        desk,
        backups,
        cloud,
        models,
        pilot,
    ):
        app.include_router(part.router, dependencies=[Depends(guard)])
    return app


app = create_app()
