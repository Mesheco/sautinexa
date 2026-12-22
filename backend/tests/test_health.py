from fastapi.testclient import TestClient

from app.config import Settings
from app.database import latest_revision
from app.main import create_app


def test_health_is_ok_when_the_database_is_ready(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["database"] == {
        "connected": True,
        "up_to_date": True,
        "revision": latest_revision(),
    }


def test_health_reports_a_database_without_migrations(database_url):
    app = create_app(Settings(database_url=database_url))
    with TestClient(app, base_url="http://localhost") as client:
        response = client.get("/api/health")

    assert response.status_code == 503
    assert response.json()["database"] == {
        "connected": True,
        "up_to_date": False,
        "revision": None,
    }


def test_health_reports_an_unreadable_database(tmp_path):
    broken = tmp_path / "broken.db"
    broken.write_bytes(b"this is not a database" * 100)
    app = create_app(Settings(database_url=f"sqlite:///{broken.as_posix()}"))
    with TestClient(app, base_url="http://localhost") as client:
        response = client.get("/api/health")

    assert response.status_code == 503
    assert response.json()["database"]["connected"] is False


def test_requests_for_another_host_are_refused(client):
    assert client.get("/api/health", headers={"host": "evil.example"}).status_code == 400
