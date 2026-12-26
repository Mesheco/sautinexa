"""Two computers and one online copy.

These always run with an online copy in memory. To repeat them with a real, empty PostgreSQL
database, set SAUTINEXA_TEST_POSTGRES to its address.
"""

import os
import threading
import time
import uuid
from contextlib import contextmanager

import pytest
from alembic import command
from fastapi.testclient import TestClient

from app.cloud import store, sync
from app.cloud.store import CloudError
from app.config import Settings
from app.database import alembic_config
from app.main import create_app
from tests.fake_cloud import FakeCloud
from tests.fakes import SILENCE, SPEECH, FakeSpeech, listen, read_until_closed
from tests.test_screen import add

POSTGRES = os.environ.get("SAUTINEXA_TEST_POSTGRES")
OWNER = POSTGRES or "postgresql://owner:secret@db.example/main"
PNG = b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 20


@pytest.fixture(params=["memory", *(["postgres"] if POSTGRES else [])])
def cloud(request, monkeypatch):
    monkeypatch.setattr(sync, "LOOK_EVERY", 3600)  # the tests say when to sync
    if request.param == "memory":
        return FakeCloud(monkeypatch)
    return RealCloud(monkeypatch)


class RealCloud:
    """The real thing, with internet that can be switched off."""

    def __init__(self, monkeypatch):
        self.internet, self.visiting = True, lambda: None
        real = store.Connection

        class Dropping(real):
            def run(connection, sql, *args, **kwargs):  # noqa: N805
                if sql == "COMMIT":
                    self.visiting()
                if not self.internet:
                    raise OSError("no internet")
                return super().run(sql, *args, **kwargs)

        def connect(*args, **kwargs):
            if not self.internet:
                raise OSError("no internet")
            return Dropping(*args, **kwargs)

        monkeypatch.setattr(store, "Connection", connect)


class Computer:
    def __init__(self, client, app, settings):
        self.client, self.app, self.settings = client, app, settings
        self.church = self.service = ""

    def get(self, path=""):
        return self.client.get(f"{self.service}{path}").json()

    def cloud(self, action="", method="PUT", **data):
        address = f"/api/churches/{self.church}/cloud{action and '/' + action}"
        return self.client.request(method, address, json=data or None)

    def sync(self):
        answer = self.cloud("sync").json()
        assert answer["good"], answer["message"]
        return answer

    def say(self, seconds=1):
        with listen(self.client, self.service) as socket:
            socket.receive_json()
            for _ in range(seconds):
                socket.send_bytes(SPEECH + SILENCE)
            socket.send_text("stop")
            read_until_closed(socket)

    def write(self, **record):
        assert self.client.put(f"{self.service}/record", json=record).status_code == 200


@pytest.fixture
def new_computer(tmp_path, sample_bibles):
    running = []

    def start(name):
        folder = tmp_path / name
        settings = Settings(
            database_url=f"sqlite:///{(folder / 'data.db').as_posix()}",
            bibles_dir=sample_bibles,
            backups_dir=folder / "backups",
            models_dir=folder / "models",
        )
        folder.mkdir()
        command.upgrade(alembic_config(settings.database_url), "head")
        app = create_app(settings, FakeSpeech())
        app.state.cloud._device = name
        client = TestClient(app, base_url="http://localhost")
        client.__enter__()
        running.append(client)
        return Computer(client, app, settings)

    yield start
    for client in running:
        client.__exit__(None, None, None)


def add_church(computer, name="Neema Chapel"):
    church = computer.client.post("/api/churches", json={"name": name}).json()
    computer.church = church["id"]
    add_service(computer, "Ibada")


def add_service(computer, name):
    path = f"/api/churches/{computer.church}/services"
    made = computer.client.post(path, json={"name": name, "starts_at": "2026-12-27T09:00:00+03:00"})
    computer.service = f"{path}/{made.json()['id']}"


@pytest.fixture
def first(new_computer, cloud):
    computer = new_computer("first")
    add_church(computer)
    computer.say()
    computer.write(title="Neema", topics=["Hope"])
    passage = add(computer.client, computer.service, "John 3:16")
    computer.client.put(f"{computer.service}/scripture/{passage['id']}/projection")
    screen = f"/api/churches/{computer.church}/screen"
    computer.client.put(f"{screen}/images/logo", content=PNG)
    computer.client.patch(f"{screen}/style", json={"theme": "wine", "both_languages": True})
    answer = computer.cloud("set-up", address=OWNER, agreed=True).json()
    assert answer["state"] == "on" and answer["good"], answer
    return computer


@pytest.fixture
def second(new_computer, first):
    computer = new_computer("second")
    join(computer, first)
    return computer


def join(computer, first):
    answer = computer.client.put("/api/cloud/join", json=first.cloud("code").json())
    assert answer.status_code == 200, answer.json()
    computer.church, computer.service = first.church, first.service


def test_a_second_computer_gets_everything(first, second):
    for path in ("/transcript", "/scripture", "/record"):
        assert second.get(path) == first.get(path)
    assert len(second.get("/transcript")) == 1
    assert second.get("/record")["passages"][0]["projected"]
    with second.client.websocket_connect(
        f"ws://localhost/api/churches/{second.church}/screen/live?view=operator",
        headers={"origin": "http://127.0.0.1:5173"},
    ) as socket:
        style = socket.receive_json()["style"]
    assert style["theme"] == "wine" and style["both_languages"] is True
    image = f"/api/churches/{second.church}/screen/images/logo?v={style['logo']}"
    assert second.client.get(image).content == PNG
    assert "already the same" in first.sync()["message"]
    assert "already the same" in second.sync()["message"]


def test_a_corrected_line_reaches_the_other_computer(first, second):
    [line] = first.get("/transcript")
    address = f"{first.service}/transcript/{line['id']}"
    corrected = first.client.patch(address, json={"text": "The right words"}).json()
    first.sync()
    second.sync()
    assert second.get("/transcript") == [corrected]
    assert corrected["heard"] == line["text"]


def test_changes_go_both_ways(first, second):
    second.say()
    second.write(preacher="Pastor Amani")
    second.sync()
    first.write(summary="Mungu ni mwema")
    first.sync()
    second.sync()
    assert first.get("/transcript") == second.get("/transcript")
    assert len(first.get("/transcript")) == 2
    for computer in (first, second):
        record = computer.get("/record")
        assert (record["title"], record["preacher"]) == ("Neema", "Pastor Amani")
        assert record["summary"] == "Mungu ni mwema"


def test_work_done_offline_is_sent_later(first, second, cloud):
    cloud.internet = False
    first.say(2)
    answer = first.cloud("sync").json()
    assert answer["good"] is False and "wait on this computer" in answer["message"]
    cloud.internet = True
    assert "Sent" in first.sync()["message"]
    second.sync()
    assert first.get("/transcript") == second.get("/transcript")
    assert len(second.get("/transcript")) == 3


def test_a_connection_that_drops_at_the_end_loses_nothing(first, second, cloud):
    second.write(preacher="Amani")
    second.sync()
    first.write(summary="Words")

    def drop():
        cloud.internet = False

    cloud.visiting = drop
    assert first.cloud("sync").json()["good"] is False
    assert first.get("/record")["preacher"] == "Amani"  # this part had arrived
    cloud.visiting, cloud.internet = lambda: None, True
    second.sync()
    assert second.get("/record")["summary"] == ""
    first.sync()
    second.sync()
    assert second.get("/record")["summary"] == "Words"


def test_words_typed_during_a_visit_are_sent_next_time(first, second, cloud):
    first.write(title="Early")

    def type_more():
        cloud.visiting = lambda: None
        first.write(title="Late")

    cloud.visiting = type_more
    first.sync()
    first.sync()
    second.sync()
    assert second.get("/record")["title"] == "Late"
    assert first.cloud(method="GET").json()["questions"] == []


@pytest.mark.parametrize("keep", ["mine", "theirs"])
def test_two_different_titles_are_a_question(first, second, keep):
    first.write(title="From the first")
    first.sync()
    second.write(title="From the second", preacher="Amani")
    [question] = second.sync()["questions"]
    assert question["field"] == "title" and question["service"] == "Ibada"
    assert (question["mine"], question["theirs"]) == ("From the second", "From the first")
    assert question["device"] == "first"

    # Until somebody answers, each computer keeps its own title. The rest is shared.
    second.sync()
    first.sync()
    assert first.get("/record")["title"] == "From the first"
    assert first.get("/record")["preacher"] == "Amani"
    assert second.get("/record")["title"] == "From the second"

    answered = second.cloud(f"questions/{question['id']}", keep=keep).json()
    assert answered["questions"] == []
    second.sync()
    first.sync()
    expected = "From the second" if keep == "mine" else "From the first"
    assert first.get("/record")["title"] == second.get("/record")["title"] == expected
    assert first.cloud(method="GET").json()["questions"] == []
    assert second.cloud(f"questions/{question['id']}", keep=keep).status_code == 409


def test_a_question_goes_away_when_both_write_the_same(first, second):
    first.write(title="One")
    first.sync()
    second.write(title="Two")
    assert second.sync()["questions"]
    first.write(title="Three", summary="More")
    first.sync()
    [question] = second.sync()["questions"]
    assert question["theirs"] == "Three"
    second.write(title="Three")
    assert second.sync()["questions"] == []


def test_a_deleted_line_is_deleted_everywhere(first, second):
    [line] = first.get("/transcript")
    first.client.delete(f"{first.service}/transcript/{line['id']}")
    first.sync()
    second.sync()
    assert second.get("/transcript") == []
    assert [one["label"] for one in second.get("/scripture")] == ["John 3:16"]


def test_two_services_with_the_same_name_are_both_kept(first, second):
    for computer in (first, second):
        add_service(computer, "Jioni")
        computer.write(title=computer.settings.backups_dir.parent.name)
    first.sync()
    for computer in (second, second, first, second):
        computer.sync()
    lists = [
        sorted(
            (one["name"], one["id"])
            for one in computer.client.get(f"/api/churches/{first.church}/services").json()
        )
        for computer in (first, second)
    ]
    assert lists[0] == lists[1]
    assert [name for name, _ in lists[0]] == ["Ibada", "Jioni", "Jioni (2)"]


def test_a_restore_is_not_undone_by_sync(first, second):
    made = first.client.put("/api/backups").json()
    first.write(title="Changed by mistake")
    first.sync()
    first.client.delete(f"/api/churches/{first.church}/screen/images/logo")
    first.client.patch(
        f"/api/churches/{first.church}/screen", json={"action": "clear", "version": 1}
    )
    state = first.client.get(f"/api/churches/{first.church}/cloud").json()
    assert state["state"] == "on"
    clear(first)
    restored = first.client.put(f"/api/backups/{made['name']}/restore")
    assert restored.status_code == 200, restored.json()

    assert first.cloud(method="GET").json()["state"] == "paused"
    assert first.get("/record")["title"] == "Neema"
    answer = first.sync()  # connects again, and asks about what differs
    assert answer["state"] == "on"
    [question] = answer["questions"]
    assert (question["mine"], question["theirs"]) == ("Neema", "Changed by mistake")


def clear(computer):
    stage = computer.app.state.stages.of(uuid.UUID(computer.church))
    if stage.state()["slide"]:
        stage.clear()


def test_the_code_never_gets_into_a_backup(first):
    code = first.cloud("code").json()["code"]
    password = store.read_code(code)[1].password
    made = first.client.put("/api/backups").json()
    import zipfile

    with zipfile.ZipFile(first.settings.backups_dir / made["name"]) as archive:
        for name in archive.namelist():
            data = archive.read(name)
            assert code.encode() not in data and password.encode() not in data
    assert password not in str(first.cloud(method="GET").json())


def test_a_church_typed_by_hand_is_replaced_only_when_it_is_empty(first, new_computer):
    third = new_computer("third")
    third.client.post("/api/churches", json={"name": "Neema Chapel"})
    join(third, first)
    assert len(third.client.get("/api/churches").json()) == 1

    fourth = new_computer("fourth")
    add_church(fourth)
    answer = fourth.client.put("/api/cloud/join", json=first.cloud("code").json())
    assert answer.status_code == 409 and "nothing was changed" in answer.json()["detail"]
    assert fourth.cloud(method="GET").json()["state"] == "off"


def test_other_churches_stay_on_their_own_computer(first, new_computer):
    add_church(first, "Second church")
    first.church = first.client.get("/api/churches").json()[0]["id"]
    first.sync()
    fifth = new_computer("fifth")
    join(fifth, first)
    assert [c["name"] for c in fifth.client.get("/api/churches").json()] == ["Neema Chapel"]


def test_a_new_code_stops_the_old_one(first, second):
    refused = first.cloud("set-up", address=OWNER, agreed=True)
    assert refused.status_code == 412
    first.cloud("set-up", address=OWNER, agreed=True, replace=True)
    first.sync()
    answer = second.cloud("sync").json()
    assert answer["good"] is False and "password" in answer["message"]
    join(second, first)
    second.sync()


def test_the_church_must_agree(first):
    assert first.cloud("set-up", address=OWNER, agreed=False).status_code == 422


def test_disconnecting_keeps_the_records(first, second, cloud):
    assert second.cloud(method="DELETE").json()["state"] == "off"
    assert second.get("/record")["title"] == "Neema"

    assert first.cloud("online-copy", method="DELETE").json()["state"] == "off"
    assert first.get("/record")["title"] == "Neema"


def test_the_other_computer_hears_that_the_online_copy_was_deleted(first, second):
    first.cloud("online-copy", method="DELETE")
    answer = second.cloud("sync").json()
    assert answer["good"] is False and "was deleted" in answer["message"]
    assert second.get("/record")["title"] == "Neema"


def test_sync_waits_while_listening(first):
    with listen(first.client, first.service) as socket:
        socket.receive_json()
        assert "Press Stop" in first.cloud("sync").json()["detail"]
        assert not first.app.state.cloud.visit_what_is_due([uuid.UUID(first.church)])
        socket.send_text("stop")
        read_until_closed(socket)


@pytest.mark.parametrize("code", ["", "hello", "SAUTINEXA1-", "SAUTINEXA1-abcd"])
def test_half_a_code_is_explained(new_computer, code):
    answer = new_computer("sixth").client.put("/api/cloud/join", json={"code": code})
    assert "whole connection code" in answer.json()["detail"]


def test_changes_are_sent_by_themselves(first, second, monkeypatch, cloud):
    monkeypatch.setattr(sync, "LOOK_EVERY", 0.05)
    monkeypatch.setattr(sync, "AFTER_A_CHANGE", 0.2)
    background = first.app.state.cloud
    background.stop()
    background._stop = threading.Event()
    background.start()
    time.sleep(0.5)
    first.write(title="By itself")
    until = time.monotonic() + 10
    while second.sync() and second.get("/record")["title"] != "By itself":
        assert time.monotonic() < until
        time.sleep(0.1)
    # And then it is quiet. Otherwise it would use up the monthly limit.
    time.sleep(0.6)
    before = background.last_synced_at(uuid.UUID(first.church))
    time.sleep(0.8)
    assert background.last_synced_at(uuid.UUID(first.church)) == before


def test_neon_addresses_are_understood():
    pasted = (
        "psql 'postgresql://neondb_owner:p%40ss@ep-cool-dark-a1-pooler.eu-central-1.aws.neon.tech"
        "/neondb?sslmode=require&channel_binding=require'"
    )
    address = store.read_owner_address(pasted)
    assert address == store.Address(
        "ep-cool-dark-a1.eu-central-1.aws.neon.tech", 5432, "neondb", "neondb_owner", "p@ss"
    )
    for wrong in ("", "hello", "postgresql://host/db", "https://console.neon.tech"):
        with pytest.raises(CloudError, match="not a connection string"):
            store.read_owner_address(wrong)


@pytest.mark.skipif(not POSTGRES, reason="Needs a real PostgreSQL")
class TestSeparation:
    """PostgreSQL itself keeps churches apart, even if SautiNexa had a mistake."""

    @contextmanager
    def database(self, computer):
        _, address = store.read_code(computer.cloud("code").json()["code"])
        with store.connect(address) as database:
            yield database

    @pytest.mark.parametrize("cloud", ["postgres"], indirect=True)
    def test_one_church_cannot_reach_another(self, first, new_computer):
        other = new_computer("other")
        add_church(other, "Other church")
        assert other.cloud("set-up", address=OWNER, agreed=True).json()["good"]
        with self.database(first) as database:
            for table in ("records", "churches"):
                query = f"SELECT DISTINCT church_id FROM sautinexa.{table}"
                assert [str(row[0]) for row in database.run(query)] == [first.church]
            database.run("DELETE FROM sautinexa.records WHERE church_id = :c", c=other.church)
            assert database.row_count == 0
        with pytest.raises(CloudError, match="row-level security"):
            with self.database(first) as database:
                database.run(
                    "INSERT INTO sautinexa.records VALUES (:c, 'line', 'x', 1, NULL, 'x')",
                    c=other.church,
                )
        with pytest.raises(CloudError, match="must be owner"):
            with self.database(first) as database:
                database.run("DROP POLICY own_church ON sautinexa.records")


def campuses(computer):
    return f"/api/churches/{computer.church}/campuses"


def put_on_campus(computer, campus_id):
    data = {"name": "Ibada", "starts_at": "2026-12-27T09:00:00+03:00", "campus_id": campus_id}
    assert computer.client.patch(computer.service, json=data).status_code == 200


def campus_of(computer):
    services = computer.client.get(f"/api/churches/{computer.church}/services").json()
    return next(s["campus_id"] for s in services if computer.service.endswith(s["id"]))


def test_campuses_reach_the_other_computer(first, second):
    made = first.client.post(campuses(first), json={"name": "Westlands"}).json()
    put_on_campus(first, made["id"])
    first.sync()
    second.sync()
    assert second.client.get(campuses(second)).json() == [made]
    assert campus_of(second) == made["id"]

    second.client.delete(f"{campuses(second)}/{made['id']}")
    second.sync()
    first.sync()
    assert first.client.get(campuses(first)).json() == [] and campus_of(first) is None
    assert first.sync()["message"] == second.sync()["message"]  # nothing goes back and forth


def test_an_online_copy_from_before_campuses_is_updated(first, new_computer, cloud):
    """As after an update from 0.9.0: neither the online copy nor what was agreed has campuses."""
    if not isinstance(cloud, FakeCloud):
        pytest.skip("This changes the online copy by hand")
    online = cloud.churches[uuid.UUID(first.church)]["rows"]
    for key, (seq, data, device) in online.items():
        if key[0] == "service":
            online[key] = (seq, data.replace('"campus_id": null, ', ""), device)
            assert "campus_id" not in online[key][1]
    with first.app.state.engine.begin() as database:
        database.exec_driver_sql(
            "UPDATE sync_rows SET data = json_remove(data, '$.campus_id') WHERE kind = 'service'"
        )
    late = new_computer("late")
    join(late, first)
    assert campus_of(late) is None
    first.sync()
    late.sync()
    rows = cloud.churches[uuid.UUID(first.church)]["rows"].items()
    assert all("campus_id" in row[1] for key, row in rows if key[0] == "service")
    assert first.get("/record")["title"] == late.get("/record")["title"] == "Neema"


@pytest.mark.skipif(not POSTGRES, reason="Needs a real PostgreSQL")
def test_an_older_sautinexa_is_told_to_update(first, cloud, monkeypatch):
    if isinstance(cloud, FakeCloud):
        pytest.skip("The copy in memory has no format")
    first.sync()
    monkeypatch.setattr(store, "FORMAT", 1)
    assert "newer SautiNexa" in first.cloud("sync").json()["message"]
