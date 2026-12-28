import json
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest
from fastapi.testclient import TestClient

from app import launch
from app.config import Settings
from app.launch import Front, Problem, bring_earlier_data, running_version


@pytest.fixture
def earlier(tmp_path):
    """The folder that SautiNexa used before it had an installer."""
    folder = tmp_path / "old" / "backend"
    (folder / "data").mkdir(parents=True)
    with closing(sqlite3.connect(folder / "data" / "sautinexa.db")) as database:
        database.execute("PRAGMA journal_mode = WAL")
        database.execute("CREATE TABLE churches (name TEXT)")
        database.execute("INSERT INTO churches VALUES ('Neema Chapel')")
        database.commit()
    (folder / "data" / "wifi-certificate.pem").write_text("certificate")
    (folder / "models" / "one").mkdir(parents=True)
    (folder / "models" / "one" / "model.onnx").write_bytes(b"large")
    return folder


@pytest.fixture
def new(tmp_path):
    return Settings(
        database_url=f"sqlite:///{(tmp_path / 'new' / 'sautinexa.db').as_posix()}",
        models_dir=tmp_path / "new" / "models",
    )


def names(file):
    with closing(sqlite3.connect(file)) as database:
        return [name for (name,) in database.execute("SELECT name FROM churches")]


def test_the_earlier_records_and_models_are_copied(earlier, new, tmp_path):
    assert bring_earlier_data(new, earlier)
    assert names(tmp_path / "new" / "sautinexa.db") == ["Neema Chapel"]
    assert (tmp_path / "new" / "wifi-certificate.pem").read_text() == "certificate"
    assert (new.models_dir / "one" / "model.onnx").read_bytes() == b"large"
    assert names(earlier / "data" / "sautinexa.db") == ["Neema Chapel"]


def test_records_that_are_already_here_are_never_replaced(earlier, new, tmp_path):
    bring_earlier_data(new, earlier)
    with closing(sqlite3.connect(tmp_path / "new" / "sautinexa.db")) as database:
        database.execute("UPDATE churches SET name = 'Newer'")
        database.commit()
    assert not bring_earlier_data(new, earlier)
    assert names(tmp_path / "new" / "sautinexa.db") == ["Newer"]


def test_a_new_computer_has_nothing_to_copy(new, tmp_path):
    assert not bring_earlier_data(new, tmp_path / "nothing")


def test_damaged_records_are_not_copied(earlier, new, tmp_path):
    for file in (earlier / "data").glob("sautinexa.db*"):
        file.unlink()
    (earlier / "data" / "sautinexa.db").write_bytes(b"not a database" * 500)
    with pytest.raises(Problem):
        bring_earlier_data(new, earlier)
    assert not list((tmp_path / "new").glob("sautinexa*"))


def test_the_dashboard_and_the_backend_share_one_address(client, tmp_path):
    pages = tmp_path / "pages"
    (pages / "assets").mkdir(parents=True)
    (pages / "index.html").write_text("the dashboard")
    (pages / "assets" / "app.js").write_text("the program")
    front = TestClient(Front(client.app, pages), base_url="http://127.0.0.1:5173")

    for page in ("/", "/projector?church=1", "/remote", "/pastor"):
        answer = front.get(page)
        assert (answer.status_code, answer.text) == (200, "the dashboard")
        assert answer.headers["cache-control"] == "no-cache"
    assert front.get("/assets/app.js").text == "the program"
    assert front.get("/api/health").json()["status"] == "ok"
    assert front.get("/nothing").status_code == 404
    assert front.get("/../sautinexa.db").status_code == 404
    assert front.get("/%2e%2e/%2e%2e/etc/passwd").status_code == 404


@pytest.mark.parametrize("status", [200, 503])
def test_a_running_sautinexa_is_recognised(status):
    class Answer(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(status)
            self.end_headers()
            self.wfile.write(json.dumps({"version": "0.10.0"}).encode())

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Answer)
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        assert running_version(f"http://127.0.0.1:{server.server_port}") == "0.10.0"
    finally:
        server.shutdown()
        server.server_close()


def test_nothing_running(monkeypatch):
    assert running_version("http://127.0.0.1:9") is None


def test_an_older_version_must_be_closed_first(monkeypatch):
    monkeypatch.setattr(launch, "running_version", lambda: "0.10.0")
    with pytest.raises(Problem, match="Another SautiNexa"):
        launch.start()
