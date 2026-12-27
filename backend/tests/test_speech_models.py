import hashlib
import io
import itertools
import tarfile
import urllib.error
from contextlib import contextmanager

import numpy as np
import pytest

from app.config import Settings
from app.speech import models
from app.speech.engine import EXAMPLE, QUIET, SAMPLE_RATE, Letters, SpeechEngine, read_wav
from app.speech.models import DownloadError, SpeechModel

settings = Settings()


def make_download(good_hash=True):
    """A small archive that is packed like the real ones."""
    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w:bz2") as archive:
        for name in ("tokens.txt", "test_wavs/0.wav", "not-needed.onnx"):
            info = tarfile.TarInfo(f"speech/{name}")
            info.size = 5
            archive.addfile(info, io.BytesIO(b"hello"))
    data = packed.getvalue()
    sha256 = hashlib.sha256(data if good_hash else b"other").hexdigest()
    files = ("tokens.txt", "test_wavs/0.wav")
    return data, SpeechModel("speech", "Speech", "speech.tar.bz2", sha256, len(data), files)


def fake_internet(monkeypatch, data, cut_after=None):
    """Serves the download. The first request can be cut off part of the way."""
    asked = []

    @contextmanager
    def urlopen(request, timeout):
        start = int((request.get_header("Range") or "bytes=0-")[6:-1])
        asked.append(start)
        end = cut_after if cut_after and len(asked) == 1 else len(data)
        response = io.BytesIO(data[start:end])
        response.status = 206 if start else 200
        yield response

    monkeypatch.setattr(models.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(models.time, "sleep", lambda seconds: None)
    return asked


def test_a_model_is_downloaded_and_unpacked(tmp_path, monkeypatch):
    data, model = make_download()
    fake_internet(monkeypatch, data)

    assert not model.installed(tmp_path)
    models.install(model, tmp_path)

    assert model.installed(tmp_path)
    assert [p.name for p in tmp_path.iterdir()] == ["speech"]
    assert not (tmp_path / "speech/not-needed.onnx").exists()


def test_a_cut_off_download_continues_where_it_stopped(tmp_path, monkeypatch):
    data, model = make_download()
    asked = fake_internet(monkeypatch, data, cut_after=50)

    models.install(model, tmp_path)

    assert asked == [0, 50]
    assert model.installed(tmp_path)


def test_a_damaged_download_is_refused(tmp_path, monkeypatch):
    data, model = make_download(good_hash=False)
    fake_internet(monkeypatch, data)

    with pytest.raises(DownloadError, match="damaged"):
        models.install(model, tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_no_internet_is_explained(tmp_path, monkeypatch):
    def urlopen(request, timeout):
        raise urllib.error.URLError("no connection")

    monkeypatch.setattr(models.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(models.time, "sleep", lambda seconds: None)
    with pytest.raises(DownloadError, match="Check your internet"):
        models.install(make_download()[1], tmp_path)


# These use the real models, so they run only after setup.ps1 has installed them.
real_models = pytest.mark.skipif(
    not all(model.installed(settings.models_dir) for model in models.NEEDED),
    reason="The speech models are not installed",
)


@pytest.fixture(scope="module")
def engine():
    engine = SpeechEngine(settings)
    engine.load("en")
    return engine


@pytest.fixture(scope="module")
def recording():
    """One sentence, with its pauses taken out so that it is a single piece of speech."""
    english = models.ENGLISH_MODEL.folder(settings.models_dir)
    audio = read_wav(english / "test_wavs/0.wav")
    tenths = audio[: len(audio) // 1600 * 1600].reshape(-1, 1600)
    return tenths[np.sqrt(np.mean(tenths**2, axis=1)) > 0.01].reshape(-1)


def text_of(heard):
    return " ".join(line.text for line in heard.lines)


def split(engine, audio):
    splitter = engine.splitter()
    found = []
    for start in range(0, len(audio), 1600):  # the dashboard sends a tenth of a second at a time
        found += splitter.feed(audio[start : start + 1600])
    return found + splitter.finish()


@real_models
def test_english_speech_becomes_text(engine, recording):
    [utterance] = split(engine, recording)
    assert "turning away her eyes" in text_of(engine.transcribe(utterance.samples, "en")).lower()


@real_models
def test_pauses_split_speech_and_keep_the_right_times(engine, recording):
    pause = np.zeros(2 * SAMPLE_RATE, dtype=np.float32)
    first, second = split(engine, np.concatenate([pause, recording, pause, recording]))

    expected_gap = (len(recording) + len(pause)) * 1000 // SAMPLE_RATE
    assert abs(second.ms_at(0) - first.ms_at(0) - expected_gap) < 100


@real_models
def test_utterances_do_not_repeat_or_lose_sound(engine, recording):
    audio = np.tile(recording, 6)
    parts = split(engine, audio)

    for part in parts:
        assert np.array_equal(part.samples, audio[part.start : part.start + len(part.samples)])
    for earlier, later in itertools.pairwise(parts):
        assert later.start >= earlier.start + len(earlier.samples) - engine.splitter().MARGIN


@real_models
def test_a_short_phrase_is_joined_to_the_next_one(engine, recording):
    phrase = recording[: SAMPLE_RATE * 3 // 2]
    pause = np.zeros(SAMPLE_RATE, dtype=np.float32)

    assert len(split(engine, np.concatenate([phrase, pause, recording]))) == 1
    assert len(split(engine, np.concatenate([phrase, pause, pause, pause, recording]))) == 2


@real_models
def test_the_kiswahili_model_writes_only_latin_letters(engine, recording):
    engine.load("sw")
    # Backwards speech is nonsense, which is when other alphabets used to appear.
    assert text_of(engine.transcribe(recording[::-1].copy(), "sw")).isascii()


@real_models
def test_a_phrase_that_is_really_repeated_is_kept(engine, recording):
    phrase = recording[: int(1.6 * SAMPLE_RATE)]
    heard = engine.transcribe(np.tile(phrase, 5), "en")
    assert heard.lines and not heard.left_out


@real_models
def test_kiswahili_is_left_out_of_english_only(engine):
    heard = engine.transcribe(read_wav(EXAMPLE), "en")
    assert heard.lines == () and heard.left_out


@real_models
def test_quiet_english_is_still_heard(engine, recording):
    quiet = engine.transcribe(recording * 0.02, "en")
    assert "turning away her eyes" in text_of(quiet)


@real_models
def test_silence_and_noise_produce_no_text(engine):
    noise = np.random.default_rng(1).normal(0, 0.01, 10 * SAMPLE_RATE).astype(np.float32)
    assert split(engine, np.zeros(10 * SAMPLE_RATE, dtype=np.float32)) == []
    assert split(engine, noise) == []


@real_models
def test_speech_without_pauses_is_still_cut_in_time(engine, recording):
    voiced = recording[SAMPLE_RATE : 5 * SAMPLE_RATE]
    parts = split(engine, np.tile(voiced, 20))
    assert max(len(part.samples) for part in parts) <= 29 * SAMPLE_RATE
    assert sum(len(part.samples) for part in parts) > 70 * SAMPLE_RATE


@real_models
def test_english_is_detected_and_written_by_the_english_model(engine, recording):
    engine.load("auto")
    [line] = engine.transcribe(recording, "auto").lines
    assert line.language == "en" and line.confidence > 0.9
    assert "turning away her eyes" in line.text
    assert line.text[0].isupper()  # and it never writes capital letters


@real_models
def test_a_piece_cut_out_of_the_middle_of_speech_is_still_heard(engine, recording):
    engine.load("auto")
    for start in (1, 2):
        piece = recording[start * SAMPLE_RATE : (start + 2) * SAMPLE_RATE]
        assert engine.transcribe(piece, "auto").lines


@real_models
def test_sound_without_words_gives_no_lines(engine):
    engine.load("auto")
    noise = np.random.default_rng(1).normal(0, 0.01, 2 * SAMPLE_RATE).astype(np.float32)
    assert engine.transcribe(noise, "auto").lines == ()


@real_models
def test_kiswahili_is_heard_again_after_an_example(engine):
    engine.load("sw")
    example = read_wav(EXAMPLE)
    hint = np.concatenate([example, QUIET])
    heard = engine._listen_for_letters(np.concatenate([hint, example]), skip=len(hint))
    assert heard.text.count("kama hayo") == 1  # once, as the example is not written
    assert heard.words[0].start < 1


@real_models
def test_broken_letters_make_the_model_listen_again(engine, monkeypatch):
    answers = iter([Letters("v wdm w", []), Letters("wanadamu wote", [])])
    monkeypatch.setattr(engine, "_listen_for_letters", lambda samples, skip=0: next(answers))
    [line] = engine.transcribe(np.ones(SAMPLE_RATE, dtype=np.float32), "sw").lines
    assert line.text == "wanadamu wote"


@real_models
def test_nothing_is_written_when_both_tries_are_broken(engine, monkeypatch):
    answers = iter([Letters("v wdm w", []), Letters("k n", [])])
    monkeypatch.setattr(engine, "_listen_for_letters", lambda samples, skip=0: next(answers))
    heard = engine.transcribe(np.ones(SAMPLE_RATE, dtype=np.float32), "sw")
    assert heard.lines == () and heard.left_out


@real_models
def test_the_longest_utterance_fits_with_the_example(engine, recording):
    engine.load("sw")
    longest = np.tile(recording, 6)[: 29 * SAMPLE_RATE]
    hint = np.concatenate([read_wav(EXAMPLE), QUIET])
    assert engine._listen_for_letters(np.concatenate([hint, longest]), skip=len(hint)).text
