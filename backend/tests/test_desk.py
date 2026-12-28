"""The Pastor's Desk. What matters most is who cannot read it."""

# ruff: noqa: F401, F811 (fixtures that come from another file)

import sqlite3
import uuid
import zipfile
from contextlib import closing
from io import BytesIO

import pytest
from docx import Document

from tests.test_access import (
    OTHER,
    browser,
    church,
    owner,
    person,
    second_church,
    sign_in,
)

SECRET = "Pray for the family of Baraka"


@pytest.fixture
def pastor(person):
    return person("pastor")


@pytest.fixture
def sermon(pastor, church):
    """A finished sermon, and its address."""
    started = pastor.post(f"{church}/desk")
    assert started.status_code == 201
    address = f"{church}/desk/{started.json()['id']}"
    words = {
        "saves": 0,
        "title": "The good shepherd",
        "preach_on": "2027-01-03",
        "message": "God leads us.",
        "passages": ["Zaburi 23:1-2", "John 3:16", "Yohana 3:16"],
        "points": ["He leads", "He feeds"],
        "body": "First line.\nSecond line.",
        "application": "Visit one neighbour.",
        "prayer": "Lead us.",
        "private_notes": SECRET,
    }
    saved = pastor.patch(address, json=words)
    assert saved.status_code == 200, saved.text
    return address


def test_a_sermon_is_kept_as_it_was_written(pastor, church, sermon):
    kept = pastor.get(sermon).json()
    assert kept["passages"] == ["Psalm 23:1-2", "John 3:16"]  # one spelling, and no repeats
    assert (kept["private_notes"], kept["points"]) == (SECRET, ["He leads", "He feeds"])
    listed = pastor.get(f"{church}/desk").json()
    assert [line["title"] for line in listed] == ["The good shepherd"]
    assert "private_notes" not in listed[0]


def test_nobody_else_can_read_change_or_delete_a_sermon(
    owner,
    person,
    church,
    sermon,
    pastor,
):
    others = [owner, person("admin"), person("pastor", username="another-pastor")]
    for other in others:
        assert other.get(f"{church}/desk").json() == []
        assert other.get(sermon).status_code == 404
        assert other.get(f"{sermon}/file.docx").status_code == 404
        assert other.patch(sermon, json={"saves": 1, "title": "Mine"}).status_code == 404
        assert other.delete(sermon).status_code == 404
        sent = {"service_id": str(uuid.uuid4()), "language": "en"}
        assert other.put(f"{sermon}/sent", json=sent).status_code == 404
    assert person("operator").get(sermon).status_code == 403
    assert pastor.get(sermon).json()["title"] == "The good shepherd"


def test_a_sermon_is_not_found_through_another_church(owner, person, church, sermon):
    second = second_church(owner)
    person("pastor", church=second, username="of-the-second")
    draft = sermon.rsplit("/", 1)[1]
    assert owner.get(f"{second}/desk/{draft}").status_code == 404


def test_without_accounts_nobody_has_a_desk(client, service):
    here = service.split("/services/")[0]
    answer = client.post(f"{here}/desk")
    assert answer.status_code == 409
    assert "sign-in" in answer.json()["detail"]


def test_two_windows_cannot_undo_each_other(pastor, sermon):
    assert pastor.patch(sermon, json={"saves": 1, "prayer": "Newer"}).json()["saves"] == 2
    late = pastor.patch(sermon, json={"saves": 1, "prayer": "Older"})
    assert late.status_code == 412
    kept = pastor.get(sermon).json()
    assert (kept["prayer"], kept["title"]) == ("Newer", "The good shepherd")


def test_a_passage_that_does_not_exist_is_refused(pastor, sermon):
    assert pastor.patch(sermon, json={"saves": 1, "passages": ["John 3:99"]}).status_code == 422
    assert pastor.get(sermon).json()["passages"] == ["Psalm 23:1-2", "John 3:16"]


def test_study_shows_the_exact_text_of_each_bible(pastor, church, settings):
    found = pastor.get(f"{church}/study", params={"passage": "Yohana 3:16", "compare": "WEB"})
    texts = found.json()["texts"]
    assert found.json()["passage"] == "John 3:16"
    assert [text["translation"] for text in texts] == ["NENO", "KJV", "WEB"]
    for text in texts:
        file = settings.bibles_dir / f"{text['translation'].lower()}.tsv"
        assert f"43\t3\t16\t{text['verses'][0]['text']}\n" in file.read_text(encoding="utf-8")
    unknown = {"passage": "John 3:16", "compare": "NIV"}
    assert pastor.get(f"{church}/study", params=unknown).status_code == 422


def test_only_the_passages_reach_the_service_and_they_wait_for_approval(
    pastor,
    owner,
    church,
    service,
    sermon,
):
    data = {"service_id": service.rsplit("/", 1)[1], "language": "sw"}
    assert pastor.put(f"{sermon}/sent", json=data).json() == {"sent": 2, "already_there": 0}
    assert pastor.put(f"{sermon}/sent", json=data).json() == {"sent": 0, "already_there": 2}
    listed = owner.get(f"{service}/scripture")
    assert SECRET not in listed.text and "good shepherd" not in listed.text
    waiting = listed.json()
    # Newest first on the operator's screen, so there they stand as the pastor planned them.
    assert [one["label"] for one in waiting] == ["Yohana 3:16", "Zaburi 23:1-2"]
    assert {one["status"] for one in waiting} == {"pending"}
    assert {one["note"] for one in waiting} == {"Planned by the pastor"}
    screen = owner.put(f"{service}/scripture/{waiting[0]['id']}/projection")
    assert screen.status_code == 409  # not before somebody approves it


def test_passages_cannot_be_sent_to_another_church(owner, pastor, sermon):
    second = second_church(owner)
    there = {"name": "Theirs", "starts_at": "2027-01-03T09:00:00+03:00"}
    other = owner.post(f"{second}/services", json=there).json()["id"]
    answer = pastor.put(f"{sermon}/sent", json={"service_id": other, "language": "en"})
    assert answer.status_code == 404


def test_the_word_file_has_private_notes_only_when_asked(pastor, sermon):
    def words(address):
        answer = pastor.get(address)
        assert answer.headers["cache-control"] == "no-store"
        return "\n".join(line.text for line in Document(BytesIO(answer.content)).paragraphs)

    plain = words(f"{sermon}/file.docx")
    assert "He leads" in plain and "Visit one neighbour." in plain and "Yohana 3:16" in plain
    assert SECRET not in plain
    assert SECRET in words(f"{sermon}/file.docx?private_notes=true")
    assert "Biblica, Inc." in plain  # its licence asks for the notice wherever the words go


def test_sermons_stay_out_of_backups_and_survive_a_restore(
    owner,
    pastor,
    sermon,
    settings,
    tmp_path,
):
    made = owner.put("/api/backups").json()
    with zipfile.ZipFile(settings.backups_dir / made["name"]) as archive:
        archive.extract("sautinexa.db", tmp_path / "copy")
    assert SECRET.encode() not in (tmp_path / "copy" / "sautinexa.db").read_bytes()
    with closing(sqlite3.connect(tmp_path / "copy" / "sautinexa.db")) as database:
        assert database.execute("SELECT count(*) FROM sermon_drafts").fetchone() == (0,)
    assert owner.put(f"/api/backups/{made['name']}/restore").status_code == 200
    assert pastor.get(sermon).json()["private_notes"] == SECRET


def test_removing_a_pastor_deletes_their_sermons(owner, pastor, church, sermon):
    person_id = next(p["id"] for p in owner.get(f"{church}/people").json() if not p["you"])
    assert owner.delete(f"{church}/people/{person_id}").status_code == 204
    assert pastor.get(sermon).status_code == 401
    with owner.app.state.engine.connect() as database:
        assert database.exec_driver_sql("SELECT count(*) FROM sermon_drafts").scalar() == 0


def test_a_pastor_who_becomes_an_operator_loses_the_desk_until_they_are_a_pastor_again(
    owner,
    pastor,
    church,
    sermon,
):
    person_id = next(p["id"] for p in owner.get(f"{church}/people").json() if not p["you"])
    owner.patch(f"{church}/people/{person_id}", json={"role": "operator"})
    assert pastor.get(sermon).status_code == 403
    owner.patch(f"{church}/people/{person_id}", json={"role": "pastor"})
    assert pastor.get(sermon).status_code == 200
