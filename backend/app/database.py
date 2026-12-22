"""Database connection, plus helpers shared by the app and the migrations."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi import Request
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import BACKEND_DIR


def configure_sqlite(connection: Any, _record: Any) -> None:
    cursor = connection.cursor()
    # SQLite ignores foreign keys unless each connection asks for them.
    cursor.execute("PRAGMA foreign_keys = ON")
    # WAL lets the dashboard read while something else is writing.
    cursor.execute("PRAGMA journal_mode = WAL")
    cursor.close()


def build_engine(database_url: str) -> Engine:
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite":
        return create_engine(url)
    if url.database and url.database != ":memory:":
        Path(url.database).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(url, connect_args={"check_same_thread": False})
    event.listen(engine, "connect", configure_sqlite)
    return engine


def alembic_config(database_url: str | None = None) -> Config:
    config = Config(BACKEND_DIR / "alembic.ini")
    if database_url:
        config.attributes["database_url"] = database_url
    return config


def latest_revision() -> str | None:
    """The newest migration that ships with this version of the code."""
    return ScriptDirectory.from_config(alembic_config()).get_current_head()


def applied_revision(engine: Engine) -> str | None:
    """The migration that the database file is actually at."""
    with engine.connect() as connection:
        return MigrationContext.configure(connection).get_current_revision()


def get_session(request: Request) -> Iterator[Session]:
    """Give each API request its own database session."""
    with Session(request.app.state.engine) as session:
        yield session
