import time

import numpy as np
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.config import Settings
from app.main import create_app
from app.speech.engine import (
    Heard,
    Line,
    SpeechError,
    Utterance,
    believable,
    clean,
    looks_kiswahili,
    one_line,
    read_pcm,
    to_words,
)

DASHBOARD = {"origin": "http://127.0.0.1:5173"}
SPEECH = np.full(16_000, 8_000, dtype="<i2").tobytes()  # one second
SILENCE = bytes(32_000)


class FakeSplitter:
    """Treats each second of sound as one utterance, and holds the last one until finish()."""

    speaking = False

    def __init__(self):
        self.position = 0
        self.held = []

    def feed(self, samples):
        ready, self.held = self.held, []
        if samples.any():
            self.held = [Utterance(self.position, samples)]
        self.position += len(samples)
        return ready

    def finish(self):
        return self.held


class FakeSpeech:
    """Stands in for the real models, which are too large for a quick test."""

    def __init__(self):
        self.texts = iter(f"line {n}" for n in range(1, 100))
        self.missing = False
        self.delay = 0
        self.previous = []

    def installed(self, language):
        return not self.missing

    def model_name(self, language):
        return f"fake-{language}"

    def load(self, language):
        if self.missing:
            raise SpeechError("The speech models are not installed yet.")

    def splitter(self):
        return FakeSplitter()

    def transcribe(self, samples, listen, previous=None):
        self.previous.append(previous)
        time.sleep(self.delay)
        text = next(self.texts)
        if isinstance(text, Exception):
            raise text
        return text if isinstance(text, Heard) else one_line(text, "sw" if listen == "sw" else "en")


@pytest.fixture
def speech():
    return FakeSpeech()


@pytest.fixture
def client(migrated_url, speech):
    app = create_app(Settings(database_url=migrated_url), speech)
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


def listen(client, service, language="en", headers=DASHBOARD):
    return client.websocket_connect(
        f"ws://localhost{service}/listen?language={language}", headers=headers
    )


def read_until_closed(socket):
    messages = []
    while not messages or messages[-1]["type"] not in ("done", "error"):
        messages.append(socket.receive_json())
    return messages


def lines(client, service):
    return [line["text"] for line in client.get(f"{service}/transcript").json()]


def wait_for(check):
    deadline = time.monotonic() + 5
    while not check():
        assert time.monotonic() < deadline, "This took too long"
        time.sleep(0.02)


def test_speech_is_shown_live_and_saved(client, service):
    with listen(client, service, "sw") as socket:
        assert socket.receive_json() == {"type": "ready"}
        for sound in (SPEECH, SILENCE, SPEECH):
            socket.send_bytes(sound)
        socket.send_text("stop")
        messages = read_until_closed(socket)

    shown = [m["line"] for m in messages if m["type"] == "line"]
    assert messages[-1]["type"] == "done"
    assert [line["text"] for line in shown] == ["line 1", "line 2"]
    assert {line["language"] for line in shown} == {"sw"}
    assert client.get(f"{service}/transcript").json() == shown


def test_listening_again_adds_to_the_same_transcript(client, service):
    for _ in range(2):
        with listen(client, service) as socket:
            socket.send_bytes(SPEECH)
            socket.send_text("stop")
            read_until_closed(socket)

    assert lines(client, service) == ["line 1", "line 2"]


def test_words_are_saved_when_the_page_is_closed_suddenly(client, service, speech):
    speech.delay = 0.1
    with listen(client, service) as socket:
        assert socket.receive_json() == {"type": "ready"}  # the dashboard waits for this too
        for _ in range(4):
            socket.send_bytes(SPEECH)

    wait_for(lambda: len(lines(client, service)) == 4)


def test_only_one_window_can_listen(client, service):
    with listen(client, service) as first:
        first.receive_json()
        with listen(client, service) as second:
            assert "already listening" in second.receive_json()["message"]
        first.send_text("stop")
        read_until_closed(first)

    with listen(client, service) as third:
        assert third.receive_json() == {"type": "ready"}


def test_an_error_is_reported_and_earlier_lines_are_kept(client, service, speech):
    speech.texts = iter(["Karibuni", RuntimeError("model failure")])
    with listen(client, service) as socket:
        socket.send_bytes(SPEECH)
        socket.send_bytes(SPEECH)
        socket.send_text("stop")
        assert read_until_closed(socket)[-1]["type"] == "error"

    assert lines(client, service) == ["Karibuni"]
    speech.texts = iter(["Tena"])
    with listen(client, service) as socket:
        assert socket.receive_json() == {"type": "ready"}


def test_blank_results_are_not_saved(client, service, speech):
    speech.texts = iter(["", "Amina"])
    with listen(client, service) as socket:
        socket.send_bytes(SPEECH)
        socket.send_bytes(SPEECH)
        socket.send_text("stop")
        read_until_closed(socket)

    assert lines(client, service) == ["Amina"]


def test_missing_models_are_explained_and_do_not_block_the_next_try(client, service, speech):
    speech.missing = True
    assert client.get("/api/speech").json() == {"auto": False, "en": False, "sw": False}
    for _ in range(2):
        with listen(client, service) as socket:
            assert "not installed" in socket.receive_json()["message"]


@pytest.mark.parametrize("headers", [{}, {"origin": "https://evil.example"}])
def test_other_websites_cannot_listen(client, service, headers):
    with pytest.raises(WebSocketDisconnect), listen(client, service, headers=headers):
        pass


def test_a_transcript_is_only_reachable_through_its_own_church(client, service):
    other = client.post("/api/churches", json={"name": "Second"}).json()["id"]
    wrong = f"/api/churches/{other}/services/{service.split('/')[-1]}"

    assert client.get(f"{wrong}/transcript").status_code == 404
    with listen(client, wrong) as socket:
        assert socket.receive_json() == {"type": "error", "message": "Service not found"}


def test_descriptions_of_sounds_are_removed():
    assert clean(" [MUSIC] Let us (water running) pray. ♪") == "Let us pray."
    assert clean("[MUSIC]") == ""


def test_audio_is_scaled_for_the_models():
    assert read_pcm(np.array([0, 16384, -32768], dtype="<i2").tobytes()).tolist() == [0, 0.5, -1]


def test_untrusted_text_is_reported_but_never_saved(client, service, speech):
    speech.texts = iter([Heard(left_out=True), "Amina"])
    with listen(client, service) as socket:
        socket.send_bytes(SPEECH)
        socket.send_bytes(SPEECH)
        socket.send_text("stop")
        messages = read_until_closed(socket)

    assert [m for m in messages if m["type"] == "left_out"] == [{"type": "left_out"}]
    assert lines(client, service) == ["Amina"]


# What the two models really wrote for the same Kiswahili recordings.
@pytest.mark.parametrize(
    ("invented", "second_opinion"),
    [
        ("I'm not going to make a video about this.", "pia haikuwa na mamlaka ya kupuuza sheria"),
        ("This is the old house of the village.", "lakini ulipanuliwa na njia ya"),
        ("I'm a real star. " * 5, "maelfu ya miaka iliyopita mwanaume aliyeitwa aristaches"),
    ],
)
def test_english_invented_from_kiswahili_is_refused(invented, second_opinion):
    assert not believable(invented, second_opinion, seconds=9)


def test_a_runaway_loop_is_refused():
    assert not believable("We are at the airport. " * 6, "reioiteopardmois", seconds=6)


@pytest.mark.parametrize(
    ("spoken", "second_opinion"),
    [
        ("Holy, holy, holy, holy is the Lord.", "holi holi holi holi is te lord"),
        ("Praise the Lord. " * 5, ""),
        # A strong accent, which the second model spells badly
        ("I will not give up. " * 5, "ayiwile nitudivapo ayiwel netdivapo ayiwele nutedivapo"),
        ("Romans chapter 8 verse 28", "ltughum shapto eight fos twenty eight"),
    ],
)
def test_real_repetition_and_accents_are_kept(spoken, second_opinion):
    assert believable(spoken, second_opinion, seconds=8)


def test_kiswahili_is_recognised_by_its_small_words():
    assert looks_kiswahili("tu katika kitabu cha esaya")
    assert not looks_kiswahili("there are interesting marble sculptures over some tombs")
    assert not looks_kiswahili("")


def two_languages():
    return Heard(
        (
            Line("bwana asifiwe", "sw", 0, 6_000, 0.99),
            Line("Praise the Lord.", "en", 6_000, None, 0.7),
        )
    )


def test_each_line_keeps_its_own_language(client, service, speech):
    speech.texts = iter([two_languages(), "Amen"])
    with listen(client, service, "auto") as socket:
        socket.send_bytes(SPEECH)
        socket.send_bytes(SPEECH)
        socket.send_text("stop")
        messages = read_until_closed(socket)

    saved = client.get(f"{service}/transcript").json()
    assert [m["line"] for m in messages if m["type"] == "line"] == saved
    assert [(line["language"], line["language_confidence"]) for line in saved] == [
        ("sw", 0.99),
        ("en", 0.7),
        ("en", None),
    ]
    assert saved[0]["spoken_at"] < saved[1]["spoken_at"] < saved[2]["spoken_at"]
    assert speech.previous == [None, "en"]  # the language carries over to the next utterance


def test_an_unknown_language_is_refused(client, service):
    with pytest.raises(WebSocketDisconnect), listen(client, service, "fr"):
        pass


def test_a_line_can_be_deleted_for_good(client, service, speech):
    speech.texts = iter([two_languages()])
    with listen(client, service, "auto") as socket:
        socket.send_bytes(SPEECH)
        socket.send_text("stop")
        read_until_closed(socket)
    unwanted = client.get(f"{service}/transcript").json()[0]["id"]

    assert client.delete(f"{service}/transcript/{unwanted}").status_code == 204
    assert lines(client, service) == ["Praise the Lord."]
    assert client.delete(f"{service}/transcript/{unwanted}").status_code == 404


def test_a_line_cannot_be_deleted_through_another_service_or_church(client, service):
    with listen(client, service) as socket:
        socket.send_bytes(SPEECH)
        socket.send_text("stop")
        read_until_closed(socket)
    line = client.get(f"{service}/transcript").json()[0]["id"]
    church = service.split("/services/")[0]
    other_service = client.post(
        f"{church}/services", json={"name": "Jioni", "starts_at": "2026-12-27T17:00:00+03:00"}
    ).json()["id"]
    other_church = client.post("/api/churches", json={"name": "Second"}).json()["id"]

    for path in (
        f"{church}/services/{other_service}",
        f"/api/churches/{other_church}/services/{service.split('/')[-1]}",
    ):
        assert client.delete(f"{path}/transcript/{line}").status_code == 404
    assert lines(client, service) == ["line 1"]


def test_letters_are_joined_into_words_with_times():
    words = to_words(list(" ni  sisi"), [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8])
    assert [(w.text, w.start, w.end) for w in words] == [("ni", 0.1, 0.2), ("sisi", 0.5, 0.8)]
    assert to_words([], []) == []
