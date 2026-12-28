import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.database import build_engine
from app.main import create_app
from app.models import BibleTranslation, BibleVerse
from app.scripture.bible import READING_ONLY, Library
from app.scripture.finder import ScriptureFinder
from app.scripture.parser import Reference
from app.scripture.quotes import QuoteFinder, Verse, split_words
from app.speech.engine import Heard, Line
from tests.fakes import SPEECH, listen, read_until_closed


def hear(client, service, speech, *lines):
    """Speaks these lines, and returns the scripture messages that the dashboard got."""
    speech.texts = iter(
        Heard((Line(line, "en"),)) if isinstance(line, str) else Heard((line,)) for line in lines
    )
    with listen(client, service, "auto") as socket:
        for _ in lines:
            socket.send_bytes(SPEECH)
        socket.send_text("stop")
        messages = read_until_closed(socket)
    assert messages[-1]["type"] == "done"
    return [m["detection"] for m in messages if m["type"] == "scripture"]


def saved(client, service):
    return client.get(f"{service}/scripture").json()


def approve(client, service, detection):
    seen = f"{detection['label']} {detection['translation']}"
    return client.patch(
        f"{service}/scripture/{detection['id']}", json={"status": "approved", "seen": seen}
    )


def test_a_spoken_reference_waits_with_its_exact_text(client, service, speech):
    [shown] = hear(client, service, speech, "Let us read John chapter 3 verse 16.")

    assert shown["label"] == "John 3:16"
    assert shown["status"] == "pending"
    assert shown["certain"]
    assert shown["translation"] == "KJV"
    assert shown["verses"] == [
        {
            "number": 16,
            "text": "For God so loved the world, that he gave his only begotten Son, that "
            "whosoever believeth in him should not perish, but have everlasting life.",
        }
    ]
    assert saved(client, service) == [shown]


def test_kiswahili_speech_shows_a_kiswahili_bible(client, service, speech):
    spoken = Line("kitabu ja warumi nane ishirinna nane", "sw")
    [shown] = hear(client, service, speech, spoken)

    assert shown["label"] == "Warumi 8:28"
    assert shown["translation"] == "NENO"
    assert shown["verses"][0]["text"].startswith("Nasi tunajua ya kuwa katika mambo yote Mungu")
    assert not shown["certain"]


def test_a_quotation_is_found_without_a_reference(client, service, speech):
    [shown] = hear(
        client, service, speech, "The Lord is my shepherd I shall not want.", "Good morning."
    )
    assert (shown["label"], shown["found_by"]) == ("Psalm 23:1", "quotation")


def test_a_passage_read_aloud_grows_in_one_card(client, service, speech):
    messages = hear(
        client,
        service,
        speech,
        "He maketh me to lie down in green pastures he leadeth me beside the still waters",
        "He restoreth my soul he leadeth me in the paths of righteousness for his name's sake",
    )
    assert [m["label"] for m in messages] == ["Psalm 23:2", "Psalm 23:2-3"]
    [card] = saved(client, service)
    assert [verse["number"] for verse in card["verses"]] == [2, 3]


def test_reading_a_passage_after_naming_it_adds_nothing(client, service, speech):
    messages = hear(
        client,
        service,
        speech,
        "Turn to John 3:16.",
        "For God so loved the world that he gave his only begotten Son",
        "John 3:16 again",
    )
    assert [m["label"] for m in messages] == ["John 3:16"]


def test_a_chapter_and_its_verse_in_one_line_need_one_card(client, service, speech):
    messages = hear(client, service, speech, "In Romans chapter 8 we also read verse 31.")
    assert [m["label"] for m in messages] == ["Romans 8:31"]


def test_approve_reject_and_undo(client, service, speech):
    [shown] = hear(client, service, speech, "Romans 8:28")
    address = f"{service}/scripture/{shown['id']}"

    assert approve(client, service, shown).json()["status"] == "approved"
    assert client.patch(address, json={"passage": "John 3:16"}).status_code == 409
    assert client.patch(address, json={"status": "pending"}).json()["status"] == "pending"
    assert client.patch(address, json={"status": "rejected"}).json()["status"] == "rejected"


def test_only_what_the_operator_saw_can_be_approved(client, service, speech):
    [shown] = hear(client, service, speech, "Romans 8:28")
    address = f"{service}/scripture/{shown['id']}"
    client.patch(address, json={"passage": "Romans 8:29"})

    assert approve(client, service, shown).status_code == 409
    assert client.patch(address, json={"status": "approved"}).status_code == 409
    assert saved(client, service)[0]["status"] == "pending"


def test_the_operator_can_correct_or_type_a_passage(client, service, speech):
    [shown] = hear(client, service, speech, "Romans 828")
    corrected = client.patch(
        f"{service}/scripture/{shown['id']}", json={"passage": "Warumi 8:28-30"}
    ).json()
    assert corrected["label"] == "Romans 8:28-30"
    assert corrected["certain"]

    typed = client.post(f"{service}/scripture", json={"passage": "yohana 3:16"}).json()
    assert (typed["label"], typed["translation"]) == ("Yohana 3:16", "NENO")
    assert typed["status"] == "pending"


@pytest.mark.parametrize("typed", ["John 3:99", "Hello", "John", "John 3:16 Romans 8:28", "3:16"])
def test_a_passage_that_does_not_exist_is_refused(client, service, typed):
    assert client.post(f"{service}/scripture", json={"passage": typed}).status_code == 422
    assert saved(client, service) == []


def test_a_verse_that_this_bible_leaves_out_cannot_be_approved(client, service):
    church = service.split("/services")[0]
    client.patch(f"{church}/bibles", json={"english_bible": "WEB"})
    typed = client.post(f"{service}/scripture", json={"passage": "Acts 8:37"}).json()
    assert typed["verses"] == []
    assert approve(client, service, typed).status_code == 409


def test_changing_the_bible_changes_waiting_passages_only(client, service, speech):
    done, waiting = hear(client, service, speech, "John 3:16", "Romans 8:28")
    approve(client, service, done)
    church = service.split("/services")[0]

    changed = client.patch(f"{church}/bibles", json={"english_bible": "WEB"}).json()
    assert changed["english_bible"] == "WEB"
    assert [d["translation"] for d in saved(client, service)] == ["KJV", "WEB"]
    assert client.patch(f"{church}/bibles", json={"kiswahili_bible": "WEB"}).status_code == 422
    assert client.patch(f"{church}/bibles", json={"english_bible": "NIV"}).status_code == 422


def test_deleting_a_line_keeps_only_decided_passages(client, service, speech):
    done, _ = hear(client, service, speech, "John 3:16 and Romans 8:28")
    approve(client, service, done)
    [line] = client.get(f"{service}/transcript").json()
    assert client.delete(f"{service}/transcript/{line['id']}").status_code == 204
    assert [d["label"] for d in saved(client, service)] == ["John 3:16"]


def test_scripture_is_only_reachable_through_its_own_church(client, service, speech):
    [shown] = hear(client, service, speech, "John 3:16")
    other = client.post("/api/churches", json={"name": "Other"}).json()
    wrong = f"/api/churches/{other['id']}/services/{service.split('/')[-1]}/scripture"
    assert client.get(wrong).status_code == 404
    assert client.patch(f"{wrong}/{shown['id']}", json={"status": "rejected"}).status_code == 404


def test_listening_again_remembers_the_chapter(client, service, speech):
    hear(client, service, speech, "Romans chapter 8")
    [shown] = hear(client, service, speech, "verse 28")
    assert shown["label"] == "Romans 8:28"
    assert not shown["certain"]


def test_a_problem_with_scripture_never_stops_the_transcript(client, service, speech, monkeypatch):
    def fail(*_):
        raise RuntimeError("broken")

    monkeypatch.setattr(ScriptureFinder, "find", fail)
    assert hear(client, service, speech, "John 3:16", "Amen.") == []
    texts = [line["text"] for line in client.get(f"{service}/transcript").json()]
    assert texts == ["John 3:16", "Amen."]


def test_listening_works_without_any_bible(migrated_url, tmp_path, speech):
    app = create_app(Settings(database_url=migrated_url, bibles_dir=tmp_path), speech)
    with TestClient(app, base_url="http://localhost") as client:
        church = client.post("/api/churches", json={"name": "Neema"}).json()
        body = {"name": "Ibada", "starts_at": "2026-12-27T09:00:00+03:00"}
        made = client.post(f"/api/churches/{church['id']}/services", json=body).json()
        service = f"/api/churches/{church['id']}/services/{made['id']}"
        assert client.get("/api/bibles").json() == []
        assert hear(client, service, speech, "John 3:16") == []
        assert client.post(f"{service}/scripture", json={"passage": "John 3:16"}).status_code == 409


def test_all_shipped_bibles_are_complete_and_have_a_licence(migrated_url, speech):
    settings = Settings(database_url=migrated_url)
    listed = json.loads((settings.bibles_dir / "bibles.json").read_text(encoding="utf-8"))
    for _ in range(2):  # the second start must not load anything twice
        with TestClient(create_app(settings, speech), base_url="http://localhost"):
            pass
    with Session(build_engine(migrated_url)) as session:
        for bible in listed:
            query = select(
                func.count(), func.count(func.distinct(BibleVerse.book)), func.min(BibleVerse.text)
            ).where(BibleVerse.translation == bible["code"])
            verses, books, _ = session.execute(query).one()
            assert (books, verses >= 31_086) == (66, True), bible["code"]
            assert session.get_one(BibleTranslation, bible["code"]).licence
        strange = select(BibleVerse).where(BibleVerse.text.regexp_match(r"[¶<>{}|_]"))
        assert session.scalars(strange).all() == []


def test_a_corrected_bible_replaces_the_old_text(migrated_url, tmp_path, speech):
    bible = {"code": "T", "name": "Test", "language": "en", "file": "t.tsv"}
    bible |= {"licence": "Test", "source": "Test"}
    (tmp_path / "bibles.json").write_text(json.dumps([bible]), encoding="utf-8")
    settings = Settings(database_url=migrated_url, bibles_dir=tmp_path)
    for text in ("old", "new"):
        (tmp_path / "t.tsv").write_text(f"1\t1\t1\t{text}\n", encoding="utf-8")
        with TestClient(create_app(settings, speech), base_url="http://localhost"):
            pass
    with Session(build_engine(migrated_url)) as session:
        assert [verse.text for verse in session.scalars(select(BibleVerse))] == ["new"]


def test_quotations_survive_misheard_words_but_ordinary_talk_is_ignored():
    folder = Settings().bibles_dir
    verses = []
    for line in (folder / "neno.tsv").read_text(encoding="utf-8").splitlines():
        book, chapter, verse, text = line.split("\t")
        verses.append((Verse(int(book), int(chapter), int(verse)), text))
    finder = QuoteFinder(verses)

    heard = "mshahara wa thambi ni mauti bali karama mungu ni uzima wa mileli"
    assert finder.find(split_words(heard)).verse == Verse(45, 6, 23)
    for talk in (
        "bwana asifiwe watu wa mungu mungu ni mwema kila wakati",
        "tunamshukuru mungu kwa siku ya leo na kwa wageni wetu wote waliofika",
        "sadaka yetu itakusanywa sasa tafadhali toeni kwa moyo wa kupenda",
        "mshahara dhambi mauti karama",  # too few words, however unusual they are
    ):
        assert finder.find(split_words(talk)) is None


def test_a_quotation_is_found_straight_after_ordinary_talk():
    verses = []
    for line in (Settings().bibles_dir / "kjv.tsv").read_text(encoding="utf-8").splitlines():
        book, chapter, verse, text = line.split("\t")
        verses.append((Verse(int(book), int(chapter), int(verse)), text))
    finder = ScriptureFinder(Library({}, {"en": QuoteFinder(verses)}))
    assert finder.find("We thank God for our visitors this morning.", "en") == []
    found = finder.find("The Lord is my shepherd, I shall not want.", "en")
    assert [one.reference for one in found] == [Reference(19, 23, 1)]


def test_bibles_for_reading_are_shown_but_not_searched_for_quotations(migrated_url, speech):
    settings = Settings(database_url=migrated_url)
    listed = json.loads((settings.bibles_dir / "bibles.json").read_text(encoding="utf-8"))
    assert {bible["code"] for bible in listed} >= set(READING_ONLY)
    with TestClient(create_app(settings, speech), base_url="http://localhost") as client:
        church = client.post("/api/churches", json={"name": "Neema"}).json()
        body = {"name": "Ibada", "starts_at": "2026-12-27T09:00:00+03:00"}
        made = client.post(f"/api/churches/{church['id']}/services", json=body).json()
        client.patch(f"/api/churches/{church['id']}/bibles", json={"english_bible": "FBV"})
        service = f"/api/churches/{church['id']}/services/{made['id']}"
        shown = client.post(f"{service}/scripture", json={"passage": "John 11:35"}).json()
        assert shown["translation"] == "FBV"
        assert shown["verses"][0]["text"] == "Then Jesus cried too."
        library = client.app.state.library.open()
    listened = [bible for bible in listed if bible["language"] == "en"]
    assert len(listened) - len(READING_ONLY) == 4
    assert len(library.quotes["en"]._verses) < 4 * 31_103
