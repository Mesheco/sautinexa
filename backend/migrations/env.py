"""Alembic runs this file to apply migrations to the SautiNexa database."""

from logging.config import fileConfig

from alembic import context

from app.config import Settings
from app.database import build_engine
from app.models import Base, UtcDateTime

config = context.config
if config.config_file_name and not config.attributes.get("quiet"):
    fileConfig(config.config_file_name, disable_existing_loggers=False)


def render_item(kind, item, _context):
    """Write our UTC time columns as plain DateTime, so old migrations never need app code."""
    if kind == "type" and isinstance(item, UtcDateTime):
        return "sa.DateTime(timezone=True)"
    return False


engine = build_engine(config.attributes.get("database_url") or Settings().database_url)

with engine.connect() as connection:
    # Some changes build a table again and remove the old one. SQLite would refuse that while other
    # records belong to it, so the links are checked at the end instead. This switch does nothing
    # inside a transaction, so it comes first.
    connection.exec_driver_sql("PRAGMA foreign_keys = OFF")
    # Everything in one step: if the power fails, the database is as it was before the update.
    connection.exec_driver_sql("BEGIN IMMEDIATE")
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_item=render_item,
        render_as_batch=True,  # SQLite needs this to change existing tables
    )
    with context.begin_transaction():
        context.run_migrations()
    if connection.exec_driver_sql("PRAGMA foreign_key_check").fetchone():
        raise RuntimeError("Some records lost what they belong to, so nothing was changed.")
    connection.commit()

engine.dispose()
