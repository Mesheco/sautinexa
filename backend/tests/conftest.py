import pytest
from alembic import command
from fastapi.testclient import TestClient

from app.config import Settings
from app.database import alembic_config
from app.main import create_app


@pytest.fixture
def database_url(tmp_path):
    return f"sqlite:///{(tmp_path / 'test.db').as_posix()}"


@pytest.fixture
def migrated_url(database_url):
    """A temporary database built by the real migrations, not your own data."""
    command.upgrade(alembic_config(database_url), "head")
    return database_url


@pytest.fixture
def client(migrated_url):
    app = create_app(Settings(database_url=migrated_url))
    with TestClient(app, base_url="http://localhost") as test_client:
        yield test_client
