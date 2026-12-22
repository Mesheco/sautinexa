"""Alembic runs this file to apply migrations to the SautiNexa database."""

from logging.config import fileConfig

from alembic import context

from app.config import Settings
from app.database import build_engine
from app.models import Base, UtcDateTime

config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name, disable_existing_loggers=False)


def render_item(kind, item, _context):
    """Write our UTC time columns as plain DateTime, so old migrations never need app code."""
    if kind == "type" and isinstance(item, UtcDateTime):
        return "sa.DateTime(timezone=True)"
    return False


engine = build_engine(config.attributes.get("database_url") or Settings().database_url)

with engine.connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_item=render_item,
        render_as_batch=True,  # SQLite needs this to change existing tables
    )
    with context.begin_transaction():
        context.run_migrations()

engine.dispose()
