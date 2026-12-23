import json

import pytest
from alembic import command
from fastapi.testclient import TestClient

from app.config import Settings
from app.database import alembic_config
from app.main import create_app
from tests.fakes import FakeSpeech


@pytest.fixture
def database_url(tmp_path):
    return f"sqlite:///{(tmp_path / 'test.db').as_posix()}"


@pytest.fixture
def migrated_url(database_url):
    """A temporary database built by the real migrations, not your own data."""
    command.upgrade(alembic_config(database_url), "head")
    return database_url


# Four chapters from three of the real Bibles, so that most tests start quickly.
SAMPLE = {("19", "23"), ("43", "3"), ("44", "8"), ("45", "8")}


@pytest.fixture(scope="session")
def sample_bibles(tmp_path_factory):
    folder = tmp_path_factory.mktemp("bibles")
    real = Settings().bibles_dir
    listed = json.loads((real / "bibles.json").read_text(encoding="utf-8"))
    listed = [bible for bible in listed if bible["code"] in ("KJV", "WEB", "NENO")]
    (folder / "bibles.json").write_text(json.dumps(listed), encoding="utf-8")
    for bible in listed:
        lines = (real / bible["file"]).read_text(encoding="utf-8").splitlines(keepends=True)
        kept = [line for line in lines if tuple(line.split("\t")[:2]) in SAMPLE]
        (folder / bible["file"]).write_text("".join(kept), encoding="utf-8")
    return folder


@pytest.fixture
def speech():
    return FakeSpeech()


@pytest.fixture
def settings(migrated_url, sample_bibles, tmp_path):
    """Everything in temporary folders, never your own data, backups or models."""
    return Settings(
        database_url=migrated_url,
        bibles_dir=sample_bibles,
        backups_dir=tmp_path / "backups",
        models_dir=tmp_path / "models",
        dashboard_dir=tmp_path / "dashboard",
        network_port=0,  # any free one
    )


@pytest.fixture
def client(settings, speech):
    app = create_app(settings, speech)
    with TestClient(app, base_url="http://localhost") as test_client:
        yield test_client


@pytest.fixture
def service(client):
    church = client.post("/api/churches", json={"name": "Neema Chapel"}).json()
    created = client.post(
        f"/api/churches/{church['id']}/services",
        json={"name": "Ibada", "starts_at": "2026-12-27T09:00:00+03:00"},
    ).json()
    return f"/api/churches/{church['id']}/services/{created['id']}"
