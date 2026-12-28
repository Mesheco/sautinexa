import time

import numpy as np
import pytest
from starlette.websockets import WebSocketDisconnect

from app.speech.engine import (
    LOUDEST,
    LOUDNESS,
    Heard,
    Line,
    clean,
    louder,
    read_pcm,
    readable,
    sounds_kiswahili,
    suspicious,
    to_words,
)
from tests.fakes import SILENCE, SPEECH, listen, read_until_closed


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


def test_sheng_words_are_explained_only_when_they_were_expected(client, service, speech):
    for choice, explained in (("auto", []), ("sheng", ["wasee"])):
        speech.texts = iter(["Karibuni wasee."])
        with listen(client, service, choice) as socket:
            socket.receive_json()
            socket.send_bytes(SPEECH)
            socket.send_text("stop")
            read_until_closed(socket)
        line = client.get(f"{service}/transcript").json()[-1]
        assert [one["word"] for one in line["sheng"]] == explained


@pytest.mark.parametrize(
    ("pause", "language", "expected"),
    [
        (1, "sw", ["Tuombe na", "tuimbe."]),
        (3, "sw", ["Tuombe na.", "Tuimbe."]),
        (1, "en", ["Tuombe na.", "Tuimbe."]),
    ],
)
def test_a_short_pause_does_not_end_a_kiswahili_sentence(
    client, service, speech, pause, language, expected
):
    speech.texts = iter(["Tuombe na.", "Tuimbe."])
    with listen(client, service, language) as socket:
        for sound in (SPEECH, *[SILENCE] * pause, SPEECH):
            socket.send_bytes(sound)
        socket.send_text("stop")
        messages = read_until_closed(socket)

    assert lines(client, service) == expected
    changed = [m["line"]["text"] for m in messages if m["type"] == "line_changed"]
    assert changed == (expected[:1] if expected[0] == "Tuombe na" else [])


def test_a_line_that_a_person_corrected_is_not_written_again(client, service, speech):
    speech.texts = iter(["Tuombe na.", "Tuimbe."])
    with listen(client, service, "sw") as socket:
        socket.send_bytes(SPEECH)
        socket.send_bytes(SILENCE)
        wait_for(lambda: lines(client, service))
        [line] = client.get(f"{service}/transcript").json()
        client.patch(f"{service}/transcript/{line['id']}", json={"text": "Tuombe sana."})
        socket.send_bytes(SPEECH)
        socket.send_text("stop")
        messages = read_until_closed(socket)

    assert lines(client, service)[0] == "Tuombe sana."
    assert "line_changed" not in [m["type"] for m in messages]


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
    assert client.get("/api/speech").json() == {
        "auto": False,
        "en": False,
        "sw": False,
        "sheng": False,
    }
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


def test_unknown_letters_are_removed():
    assert clean("Let us <unk> pray.") == "Let us pray."
    assert clean("<unk>") == ""


def test_quiet_sound_is_made_louder_without_distortion():
    speech = np.sin(np.arange(16_000) / 5).astype(np.float32)
    assert np.sqrt(np.mean(louder(speech * 0.005) ** 2)) == pytest.approx(LOUDNESS, rel=0.01)
    assert np.array_equal(louder(speech * 0.5), speech * 0.5)  # already loud enough
    knock = speech * 0.005
    knock[100] = 0.9
    assert np.abs(louder(knock)).max() <= LOUDEST + 0.001
    silence = np.zeros(100, dtype=np.float32)
    assert np.array_equal(louder(silence), silence)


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


@pytest.mark.parametrize(
    "text",
    [
        "tu katika kitabu cha esaya",
        # What the English model wrote when it was given Kiswahili
        "Wakati uliengambo, kwamara akwanza, watu alikwa pengina nasubira",
    ],
)
def test_kiswahili_is_recognised_by_its_spelling(text):
    assert sounds_kiswahili(text)


@pytest.mark.parametrize(
    "text",
    [
        "there are interesting marble sculptures over some tombs",
        "Holy, holy, holy, holy is the Lord.",
        "I will not give up. " * 5,
        "Romans chapter 8 verse 28",
        "",
    ],
)
def test_english_and_real_repetition_are_not_taken_for_kiswahili(text):
    assert not sounds_kiswahili(text)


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


def test_unknown_sounds_are_not_words():
    assert clean("<unk>") == ""
    assert clean("bwana <unk> asifiwe") == "bwana asifiwe"
    assert to_words(["n", "i", " ", "<unk>"], [0, 0.1, 0.2, 0.3])[0].text == "ni"
    assert len(to_words(["n", "i", " ", "<unk>"], [0, 0.1, 0.2, 0.3])) == 1


# The first two were on a real screen. The model had taken Kiswahili for another alphabet.
@pytest.mark.parametrize("text", ["v wdm w", "amni my wndm mwez k nltfr", "n", ""])
def test_text_without_real_words_is_refused(text):
    assert suspicious(text, seconds=3)
    assert not readable(text)


@pytest.mark.parametrize(
    "text",
    [
        "bwana asifiwe",
        "my God, why",
        "Amen.",
        "Psalm 23",
        "28",
        "ni",
        "faunaleta furambayo wanadamu awezi leta",
    ],
)
def test_real_words_are_kept(text):
    assert readable(text)


def test_normal_speech_is_not_checked_twice():
    assert not suspicious("tufungue biblia zetu katika kitabu cha warumi", seconds=4)
    assert not suspicious("let us open our bibles to the book of romans", seconds=4)
