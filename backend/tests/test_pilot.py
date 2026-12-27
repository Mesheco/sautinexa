import pytest

from app.pilot.readings import ENGLISH, KISWAHILI, PASSAGES, READINGS
from app.pilot.results import slow
from app.pilot.score import compare, count_passages, mistakes, words_of
from app.scripture.bible import LibraryShelf, load_bibles
from app.scripture.finder import ScriptureFinder
from app.scripture.parser import Reference
from app.speech.engine import Heard, Line
from tests.fakes import DASHBOARD, SPEECH, listen, read_until_closed


def kinds(said, heard):
    return [step.kind for step in compare(said.split(), heard.split())]


# Counting mistakes


def test_mistakes_are_counted_like_the_word_error_rate():
    assert kinds("the rain has come", "the rain has come") == ["same"] * 4
    assert sorted(kinds("the rain has come", "the train come")) == [
        "changed", "missed", "same", "same",
    ]  # fmt: skip
    assert kinds("the rain has come", "the rain has come today")[-1] == "added"
    assert mistakes(compare("a b c".split(), [])) == 3
    assert mistakes(compare([], "a b".split())) == 2


def test_capital_letters_and_punctuation_are_not_mistakes():
    assert words_of("Good morning, church! Don’t go—stay.") == words_of(
        "good morning church don't go stay"
    )


def test_a_chapter_before_its_verse_is_not_a_wrong_passage():
    expected = (Reference(45, 8, 28), Reference(43, 3, 16))
    found, wrong = count_passages(
        expected, [Reference(45, 8), Reference(45, 8, 28), Reference(45, 8, 20), Reference(1, 1)]
    )
    assert found == [Reference(45, 8, 28)]
    assert wrong == [Reference(45, 8, 20), Reference(1, 1)]


def test_the_slow_delay_covers_19_of_20():
    assert slow([100]) == 100
    assert slow(list(range(1, 21))) == 19
    assert slow(list(range(1, 101))) == 95


# The texts


@pytest.mark.parametrize("reading", READINGS.values(), ids=lambda reading: reading.code)
def test_the_texts_have_no_digits(reading):
    assert not any(letter.isdigit() for letter in reading.text)


def test_the_passages_can_be_found_when_every_word_is_heard_well(tmp_path):
    from app.config import Settings
    from app.database import build_engine
    from app.models import Base

    engine = build_engine(f"sqlite:///{(tmp_path / 'all.db').as_posix()}")
    Base.metadata.create_all(engine)
    load_bibles(engine, Settings().bibles_dir)
    finder = ScriptureFinder(LibraryShelf(engine).open())
    found = []
    for number, line in enumerate(PASSAGES.text.splitlines()):
        found += [one.reference for one in finder.find(line, "en" if number < 5 else "sw")]
    engine.dispose()
    assert found == list(PASSAGES.passages)


# Reading aloud


def church_of(service):
    return service.split("/services/")[0]


def read_aloud(client, service, speech, texts, reading="english", language="auto"):
    speech.texts = iter(texts)
    address = (
        f"ws://localhost{church_of(service)}/voice-tests/listen"
        f"?reading={reading}&language={language}&microphone=Church%20mixer"
    )
    with client.websocket_connect(address, headers=DASHBOARD) as socket:
        for _ in texts:
            socket.send_bytes(SPEECH)
        socket.send_text("stop")
        return read_until_closed(socket)


def results(client, service):
    return client.get(f"{church_of(service)}/voice-tests").json()["results"]


def test_reading_aloud_counts_wrong_words(client, service, speech):
    heard = ENGLISH.text.replace("market", "basket").replace("seed ", "")
    messages = read_aloud(client, service, speech, [heard])

    assert [m["type"] for m in messages if m["type"] != "status"] == [
        "ready", "line", "result", "done",
    ]  # fmt: skip
    result = next(m for m in messages if m["type"] == "result")
    assert result["test"]["mistakes"] == 2
    assert result["test"]["total"] == len(ENGLISH.text.split())
    assert [s for s in result["steps"] if s["kind"] != "same"] == [
        {"kind": "changed", "said": "market", "heard": "basket"},
        {"kind": "missed", "said": "seed", "heard": ""},
    ]
    assert result["written"] == heard  # with its capitals and punctuation
    [saved] = results(client, service)
    assert saved == result["test"]
    assert (saved["microphone"], saved["language"]) == ("Church mixer", "auto")
    assert saved["typical_delay_ms"] >= 0


def test_a_test_does_not_become_part_of_the_transcript(client, service, speech):
    read_aloud(client, service, speech, [KISWAHILI.text], "kiswahili", "sw")
    assert client.get(f"{service}/transcript").json() == []
    assert client.get(f"{service}/scripture").json() == []


def test_a_text_that_was_not_finished_gets_no_number(client, service, speech):
    messages = read_aloud(client, service, speech, ["Good morning church. It is good."])
    result = next(m for m in messages if m["type"] == "result")
    assert result["test"] is None
    assert results(client, service) == []


def test_silence_gives_no_result(client, service, speech):
    messages = read_aloud(client, service, speech, [Heard(left_out=True)])
    assert "result" not in [m["type"] for m in messages]


def test_reading_passages_counts_missed_and_wrong_ones(client, service, speech):
    lines = PASSAGES.text.splitlines()
    lines[2] = "David tells us in Psalm twenty-three, verse four."
    messages = read_aloud(client, service, speech, lines, "passages")
    result = next(m for m in messages if m["type"] == "result")
    # The test Bibles hold only John 3, Romans 8, Psalm 23 and Acts 8.
    assert result["test"]["total"] == 10
    assert result["test"]["mistakes"] == 8
    assert result["test"]["wrong_passages"] == 1
    assert "Psalm 23:1" in result["missed"][0]
    assert "23:4" in result["wrong"][0]


def test_a_test_waits_until_listening_has_ended(client, service, speech):
    with listen(client, service) as first:
        first.receive_json()
        messages = read_aloud(client, service, speech, [])
        assert "already listening" in messages[-1]["message"]
        first.send_text("stop")
        read_until_closed(first)


def test_a_result_can_be_deleted(client, service, speech):
    read_aloud(client, service, speech, [ENGLISH.text])
    [saved] = results(client, service)
    address = f"{church_of(service)}/voice-tests/{saved['id']}"
    assert client.delete(address).status_code == 204
    assert client.delete(address).status_code == 404
    assert results(client, service) == []


# A real service


def rows(client, service):
    answer = client.get(f"{service}/results").json()
    return {row["label"]: row["value"] for row in answer["rows"]}


def hear(client, service, speech, *texts):
    speech.texts = iter(texts)
    with listen(client, service, "auto") as socket:
        for _ in texts:
            socket.send_bytes(SPEECH)
        socket.send_text("stop")
        read_until_closed(socket)


def decide(client, service, label, status, passage=None):
    one = next(d for d in client.get(f"{service}/scripture").json() if d["label"] == label)
    address = f"{service}/scripture/{one['id']}"
    if passage:
        one = client.patch(address, json={"passage": passage}).json()
    seen = f"{one['label']} {one['translation']}"
    assert client.patch(address, json={"status": status, "seen": seen}).status_code == 200


def test_a_service_without_listening_has_no_results(client, service):
    assert rows(client, service) == {}


def test_the_results_of_a_service(client, service, speech):
    hear(
        client,
        service,
        speech,
        "Let us read Romans chapter eight verse twenty eight",
        "John chapter three verse sixteen",
        "and now John chapter three verse six",
        "Heard Romans chapter eight verse three",
    )
    decide(client, service, "Romans 8:28", "approved")
    decide(client, service, "John 3:16", "approved", "John 3:17")
    decide(client, service, "John 3:6", "rejected")

    found = rows(client, service)
    assert found["Detected passages that were right"] == "1 of 3"
    assert found["Transcript lines corrected"] == "0 of 4"
    assert found["Memory used"].endswith("GB")
    assert "Spoken passages that were detected" not in found

    answer = client.put(f"{service}/results", json={"missed": 2, "wrong_on_screen": 0}).json()
    assert (answer["missed"], answer["wrong_on_screen"]) == (2, 0)
    found = rows(client, service)
    assert found["Spoken passages that were detected"] == "1 of 4"
    assert found["Wrong passages on the projector"] == "0"
    assert client.put(f"{service}/results", json={"missed": -1}).status_code == 422


def test_the_results_have_no_words_from_the_sermon(client, service, speech):
    hear(client, service, speech, "A private prayer for Wanjiku")
    assert "Wanjiku" not in client.get(f"{service}/results").text


# Correcting a line


def test_a_line_can_be_corrected_and_its_first_words_are_kept(client, service, speech):
    hear(client, service, speech, "Turn to Romance eight")
    [line] = client.get(f"{service}/transcript").json()
    address = f"{service}/transcript/{line['id']}"

    changed = client.patch(address, json={"text": "  Turn to\nRomans eight "}).json()
    assert (changed["text"], changed["heard"]) == ("Turn to Romans eight", "Turn to Romance eight")
    changed = client.patch(address, json={"text": "Turn to Romans 8"}).json()
    assert changed["heard"] == "Turn to Romance eight"
    assert client.get(f"{service}/transcript").json() == [changed]
    assert rows(client, service)["Transcript lines corrected"] == "1 of 1"

    back = client.patch(address, json={"text": "Turn to Romance eight"}).json()
    assert back["heard"] is None


def test_a_line_cannot_be_emptied_or_changed_from_another_service(client, service, speech):
    hear(client, service, speech, "Turn to Romans")
    [line] = client.get(f"{service}/transcript").json()
    assert client.patch(f"{service}/transcript/{line['id']}", json={"text": " "}).status_code == 422
    other = client.post(
        f"{church_of(service)}/services",
        json={"name": "Jioni", "starts_at": "2026-12-27T18:00:00+03:00"},
    ).json()
    address = f"{church_of(service)}/services/{other['id']}/transcript/{line['id']}"
    assert client.patch(address, json={"text": "Hello"}).status_code == 404


def test_two_languages_in_one_piece_of_speech_have_one_delay(client, service, speech):
    both = Heard((Line("Karibu", "sw", 0, 8_000, 0.9), Line("Welcome", "en", 8_000, None, 0.9)))
    hear(client, service, speech, both)
    assert rows(client, service)["Transcript lines corrected"] == "0 of 2"
