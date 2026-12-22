import uuid
from datetime import UTC, datetime

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings
from app.database import alembic_config, build_engine
from app.main import create_app
from app.models import Church, Service


def test_migrations_match_the_models(migrated_url):
    # Fails if someone changes models.py and forgets to create a migration.
    command.check(alembic_config(migrated_url))


def test_migrations_can_be_undone(migrated_url):
    command.downgrade(alembic_config(migrated_url), "base")
    assert inspect(build_engine(migrated_url)).get_table_names() == ["alembic_version"]


def test_a_service_must_belong_to_a_real_church(migrated_url):
    with Session(build_engine(migrated_url)) as session:
        session.add(Service(church_id=uuid.uuid4(), name="Ibada", starts_at=datetime.now(UTC)))
        with pytest.raises(IntegrityError):
            session.commit()


def test_data_survives_a_restart(migrated_url):
    settings = Settings(database_url=migrated_url)
    with TestClient(create_app(settings), base_url="http://localhost") as client:
        client.post("/api/churches", json={"name": "Neema Chapel"})
    with TestClient(create_app(settings), base_url="http://localhost") as client:
        assert [c["name"] for c in client.get("/api/churches").json()] == ["Neema Chapel"]


def test_the_database_refuses_blank_names(migrated_url):
    with Session(build_engine(migrated_url)) as session:
        session.add(Church(name="   "))
        with pytest.raises(IntegrityError):
            session.commit()
