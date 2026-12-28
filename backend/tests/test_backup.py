import json
import sqlite3
import zipfile
from contextlib import closing

import pytest
from alembic import command

from app import backup
from app.backup import BackupError, DamagedDatabase
from app.config import Settings
from app.database import alembic_config, latest_revision
from app.main import create_app
from tests.fakes import SILENCE, SPEECH, listen, read_until_closed
from tests.test_screen import add


def names(client):
    return [church["name"] for church in client.get("/api/churches").json()]


def make(client):
    response = client.put("/api/backups")
    assert response.status_code == 201
    return response.json()


def listed(client):
    return client.get("/api/backups").json()["backups"]


def rebuild(settings, name, change=None, about=None):
    """Writes a backup again with another database or description, and a correct checksum."""
    path = settings.backups_dir / name
    work = settings.backups_dir / "changed.db"
    with zipfile.ZipFile(path) as archive:
        described = json.loads(archive.read(backup.DESCRIPTION))
        work.write_bytes(archive.read(backup.DATABASE))
    if change:
        with closing(sqlite3.connect(work)) as database:
            database.executescript(change)
    described["sha256"] = backup.hashlib.sha256(work.read_bytes()).hexdigest()
    described.update(about or {})
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(backup.DESCRIPTION, json.dumps(described))
        archive.write(work, backup.DATABASE)


def test_a_backup_brings_everything_back(client, service, speech):
    with listen(client, service) as socket:
        socket.receive_json()
        socket.send_bytes(SPEECH + SILENCE)
        socket.send_text("stop")
        read_until_closed(socket)
    approved = client.post(f"{service}/scripture", json={"passage": "John 3:16"}).json()
    client.put(f"{service}/record", json={"title": "Neema", "summary": "Mungu ni mwema"})
    lines = client.get(f"{service}/transcript").json()
    made = make(client)
    assert (made["kind"], made["churches"], made["services"], made["lines"]) == ("manual", 1, 1, 1)

    client.delete(f"{service}/transcript/{lines[0]['id']}")
    client.put(f"{service}/record", json={"title": "Changed"})
    client.post("/api/churches", json={"name": "Added later"})

    before = client.put(f"/api/backups/{made['name']}/restore")

    assert before.status_code == 200
    assert names(client) == ["Neema Chapel"]
    assert client.get(f"{service}/transcript").json() == lines
    assert client.get(f"{service}/record").json()["title"] == "Neema"
    # The Bible text is not in the backup, so this shows that it was loaded again.
    [passage] = client.get(f"{service}/scripture").json()
    assert passage["verses"] == approved["verses"] and passage["verses"]
    assert client.get("/api/health").status_code == 200

    # A restore can be undone with the backup that it made.
    assert before.json()["kind"] == "before-restore"
    client.put(f"/api/backups/{before.json()['name']}/restore")
    assert names(client) == ["Added later", "Neema Chapel"]
    # And saving still works afterwards.
    assert client.post("/api/churches", json={"name": "New"}).status_code == 201


def test_a_backup_does_not_hold_the_bibles(client, settings, service):
    made = make(client)
    with zipfile.ZipFile(settings.backups_dir / made["name"]) as archive:
        copy = settings.backups_dir / "look.db"
        copy.write_bytes(archive.read(backup.DATABASE))
    with closing(sqlite3.connect(copy)) as database:
        assert database.execute("SELECT count(*) FROM bible_verses").fetchone() == (0,)
        assert database.execute("SELECT count(*) FROM bible_translations").fetchone() == (3,)


def test_a_backup_can_move_to_another_computer(
    client, settings, service, tmp_path, sample_bibles, speech
):
    from fastapi.testclient import TestClient

    file = client.get(f"/api/backups/{make(client)['name']}/file")
    assert file.headers["content-type"] == "application/zip"

    other = settings.model_copy(
        update={
            "database_url": f"sqlite:///{(tmp_path / 'other.db').as_posix()}",
            "backups_dir": tmp_path / "other backups",
        }
    )
    command.upgrade(alembic_config(other.database_url), "head")
    with TestClient(create_app(other, speech), base_url="http://localhost") as second:
        added = second.put("/api/backups/file", content=file.content)
        assert added.json()["kind"] == "added"
        assert names(second) == []  # nothing changes until it is restored
        second.put(f"/api/backups/{added.json()['name']}/restore")
        assert names(second) == ["Neema Chapel"]


@pytest.mark.parametrize("content", [b"", b"not a zip", b"PK\x03\x04 broken"])
def test_other_files_are_refused(client, settings, content):
    response = client.put("/api/backups/file", content=content)
    assert response.status_code == 409
    assert "not a SautiNexa backup" in response.json()["detail"]
    assert list(settings.backups_dir.iterdir()) == []


def test_a_damaged_backup_changes_nothing(client, settings, service):
    made = make(client)
    path = settings.backups_dir / made["name"]
    data = bytearray(path.read_bytes())
    middle = len(data) // 2
    data[middle : middle + 50] = bytes(50)
    path.write_bytes(data)

    response = client.put(f"/api/backups/{made['name']}/restore")
    assert response.status_code == 409
    assert "damaged" in response.json()["detail"]
    assert names(client) == ["Neema Chapel"]
    assert [one["kind"] for one in listed(client)] == ["manual"]


@pytest.mark.parametrize(
    ("change", "about", "reason"),
    [
        ("UPDATE alembic_version SET version_num = '9999'", None, "newer SautiNexa"),
        (None, {"format": 2}, "newer SautiNexa"),
        (None, {"sha256": "0" * 64}, "damaged"),
        ("DROP TABLE alembic_version", None, "not made by SautiNexa"),
        ("PRAGMA foreign_keys = OFF; DELETE FROM churches", None, "damaged"),
        (
            "CREATE TRIGGER t AFTER INSERT ON churches BEGIN DELETE FROM services; END",
            None,
            "not made by SautiNexa",
        ),
    ],
)
def test_unsafe_backups_are_refused(client, settings, service, change, about, reason):
    made = make(client)
    rebuild(settings, made["name"], change, about)
    with pytest.raises(BackupError, match=reason):
        backup.restore(settings, made["name"])
    assert names(client) == ["Neema Chapel"]


@pytest.mark.parametrize("name", ["..%2Ftest.db", "test.db", "sautinexa-manual-1.zip"])
def test_only_backups_can_be_read(client, name):
    assert client.get(f"/api/backups/{name}/file").status_code in (404, 409)


def test_a_restore_waits_until_listening_and_projecting_have_ended(client, service):
    made = make(client)
    with listen(client, service) as socket:
        socket.receive_json()
        response = client.put(f"/api/backups/{made['name']}/restore")
        assert "Press Stop" in response.json()["detail"]
        # Making a backup is always possible.
        make(client)
        socket.send_text("stop")
        read_until_closed(socket)

    passage = add(client, service, "John 3:16")
    client.put(f"{service}/scripture/{passage['id']}/projection")
    response = client.put(f"/api/backups/{made['name']}/restore")
    assert "Clear the projector" in response.json()["detail"]


def test_an_older_backup_is_updated(settings, tmp_path):
    old = settings.model_copy(
        update={"database_url": f"sqlite:///{(tmp_path / 'old.db').as_posix()}"}
    )
    command.upgrade(alembic_config(old.database_url), "0002")
    with closing(sqlite3.connect(tmp_path / "old.db")) as database:
        database.execute(
            "INSERT INTO churches (id, name, created_at) "
            "VALUES ('0123456789abcdef0123456789abcdef', 'Old church', '2026-12-22 09:00:00')"
        )
        database.commit()
    made = backup.make_backup(old, "manual")

    backup.restore(settings, made.name)

    with closing(sqlite3.connect(tmp_path / "test.db")) as database:
        assert database.execute("SELECT name FROM churches").fetchone() == ("Old church",)
        assert database.execute("SELECT version_num FROM alembic_version").fetchone() == (
            latest_revision(),
        )


def test_a_damaged_data_file_is_set_aside(settings, migrated_url, tmp_path):
    # Without the running app, as in restore.ps1. Windows cannot move a file that is still open.
    with closing(sqlite3.connect(tmp_path / "test.db")) as database:
        database.execute(
            "INSERT INTO churches (id, name, created_at) "
            "VALUES ('0123456789abcdef0123456789abcdef', 'Neema Chapel', '2026-12-22 09:00:00')"
        )
        database.commit()
    made = backup.make_backup(settings, "manual")
    live = tmp_path / "test.db"
    for ending in ("-wal", "-shm"):
        live.with_name(live.name + ending).unlink(missing_ok=True)
    live.write_bytes(b"this is not a database" * 500)

    with pytest.raises(DamagedDatabase, match="restore.ps1"):
        backup.backup_today(settings)
    assert backup.restore(settings, made.name) is None

    with closing(sqlite3.connect(live)) as database:
        assert database.execute("SELECT name FROM churches").fetchone() == ("Neema Chapel",)
    [kept] = tmp_path.glob("damaged-*-test.db")
    assert kept.read_bytes().startswith(b"this is not a database")


def test_one_automatic_backup_each_day(settings, client, service, monkeypatch):
    assert backup.backup_today(settings).kind == "auto"
    assert backup.backup_today(settings) is None

    # An update is about to change the database, so there is one more.
    monkeypatch.setattr(backup, "latest_revision", lambda: "9999")
    assert backup.backup_today(settings) is not None


def test_no_automatic_backup_of_nothing(settings, migrated_url, tmp_path):
    assert backup.backup_today(settings) is None
    missing = settings.model_copy(update={"database_url": f"sqlite:///{tmp_path}/none.db"})
    assert backup.backup_today(missing) is None
    assert not settings.backups_dir.exists()


def test_old_automatic_backups_are_deleted_but_yours_are_kept(settings, client, service):
    mine = [backup.make_backup(settings, "manual").name for _ in range(3)]
    automatic = [backup.make_backup(settings, "auto") for _ in range(16)]
    left = backup.list_backups(settings)
    assert sorted(one.name for one in left if one.kind == "manual") == sorted(mine)
    assert len([one for one in left if one.kind == "auto"]) == 14
    assert automatic[-1].name in [one.name for one in left]


def test_a_problem_with_the_disk_is_explained(settings, client, service, tmp_path):
    (tmp_path / "file").write_text("in the way")
    blocked = settings.model_copy(update={"backups_dir": tmp_path / "file"})
    with pytest.raises(BackupError, match="cannot be used"):
        backup.make_backup(blocked, "manual")


def test_the_restore_command_asks_first(settings, client, service, monkeypatch, capsys):
    make(client)
    client.post("/api/churches", json={"name": "Added later"})
    monkeypatch.setattr(backup, "Settings", lambda: settings)

    for answer, code in (("", 0), ("7", 1), ("x", 1)):
        monkeypatch.setattr("builtins.input", lambda _question, answer=answer: answer)
        assert backup.main(["restore"]) == code
        assert "Nothing was changed" in capsys.readouterr().out
    assert len(names(client)) == 2

    monkeypatch.setattr("builtins.input", lambda _question: "1")
    assert backup.main(["restore"]) == 0
    assert names(client) == ["Neema Chapel"]


def test_backups_are_kept_outside_the_program_folder():
    from app.config import BACKEND_DIR

    assert BACKEND_DIR.parent not in Settings().backups_dir.parents
