import uuid
from datetime import UTC, datetime

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text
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


def test_older_lines_get_the_language_of_their_session(database_url):
    config = alembic_config(database_url)
    command.upgrade(config, "0002")
    now = "'2026-12-22 09:00:00'"
    with build_engine(database_url).begin() as old:
        for statement in (
            f"INSERT INTO churches (id, name, created_at) VALUES ('c', 'Neema', {now})",
            "INSERT INTO services (id, church_id, name, starts_at, created_at) "
            f"VALUES ('s', 'c', 'Ibada', {now}, {now})",
            "INSERT INTO audio_sessions (id, service_id, language, model, started_at) "
            f"VALUES ('a', 's', 'sw', 'omnilingual', {now}), ('b', 's', 'en', 'whisper', {now})",
            "INSERT INTO transcript_segments "
            "(id, audio_session_id, start_ms, end_ms, text, created_at) "
            f"VALUES ('1', 'a', 0, 5, 'karibuni', {now}), ('2', 'b', 0, 5, 'Welcome', {now})",
        ):
            old.execute(text(statement))
    command.upgrade(config, "head")

    with build_engine(database_url).connect() as new:
        query = "SELECT text, language, language_confidence FROM transcript_segments ORDER BY id"
        assert new.execute(text(query)).all() == [("karibuni", "sw", None), ("Welcome", "en", None)]


def test_services_with_transcripts_survive_the_update_from_0_9(database_url):
    config = alembic_config(database_url)
    command.upgrade(config, "0007")
    now = "'2026-12-22 09:00:00'"
    church, service, session = (uuid.uuid4().hex for _ in range(3))
    with build_engine(database_url).begin() as old:
        for statement in (
            f"INSERT INTO churches (id, name, created_at) VALUES ('{church}', 'Neema', {now})",
            "INSERT INTO services (id, church_id, name, starts_at, created_at) "
            f"VALUES ('{service}', '{church}', 'Ibada', {now}, {now})",
            "INSERT INTO audio_sessions (id, service_id, language, model, started_at) "
            f"VALUES ('{session}', '{service}', 'sw', 'omnilingual', {now})",
        ):
            old.execute(text(statement))
    command.upgrade(config, "head")
    with Session(build_engine(database_url)) as new:
        kept = new.query(Service).one()
        assert (kept.name, kept.campus_id) == ("Ibada", None)
        assert new.execute(text("SELECT count(*) FROM audio_sessions")).scalar() == 1


def test_people_keep_their_roles_in_the_update_that_adds_pastors(database_url):
    config = alembic_config(database_url)
    command.upgrade(config, "0011")
    user, church = uuid.uuid4().hex, uuid.uuid4().hex
    with build_engine(database_url).begin() as old:
        for statement in (
            "INSERT INTO users (id, username, name, password, owner, created_at) "
            f"VALUES ('{user}', 'grace', 'Grace', 'x', 0, '2026-12-23 09:00:00')",
            "INSERT INTO memberships (user_id, church_id, role) "
            f"VALUES ('{user}', '{church}', 'operator')",
        ):
            old.execute(text(statement))
    command.upgrade(config, "head")
    engine = build_engine(database_url)
    with engine.begin() as new:
        assert new.execute(text("SELECT role FROM memberships")).all() == [("operator",)]
        new.execute(text("UPDATE memberships SET role = 'pastor'"))
    with engine.connect() as new, pytest.raises(IntegrityError):
        new.execute(text("UPDATE memberships SET role = 'king'"))
    command.downgrade(config, "0011")
    with engine.connect() as again:
        assert again.execute(text("SELECT role FROM memberships")).all() == [("operator",)]
