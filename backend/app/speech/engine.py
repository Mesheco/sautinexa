"""Finds speech in the audio and turns it into text, using models on this computer."""

import itertools
import logging
import os
import re
import threading
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from app.config import HOW_TO_REPAIR, Settings
from app.speech.language import Language, Listen, Word, evidence, find_languages
from app.speech.models import ENGLISH_MODEL, KISWAHILI_MODEL, VOICE_DETECTOR
from app.speech.sheng import sheng_words
from app.speech.spelling import Moment, WithSheng, WordList, likely_letters, mend, spell
from app.speech.writing import Writer

logger = logging.getLogger(__name__)

SAMPLE_RATE = 16_000
# Both models often miss words, or write nothing, when a sound starts or ends in the middle of
# speech. A little silence added on each side prevents most of that.
QUIET = np.zeros(SAMPLE_RATE // 4, dtype=np.float32)

# The Kiswahili model writes "<unk>" for a sound it has no letter for.
NOT_SPEECH = re.compile(r"<[^>]*>")


# The English model misses words in quiet sound, so quiet sound is made about this loud first.
LOUDNESS = 0.08
LOUDEST = 0.95  # louder than this would be cut off and distorted

# Clear Kiswahili, played to the model before sound that it wrote badly. See _hear_letters.
EXAMPLE = Path(__file__).with_name("kiswahili_example.wav")
MOMENT = 0.02  # seconds. The Kiswahili model gives its letters 50 times a second
SLOWEST_LETTERS = 4  # letters a second. Normal speech has 6 to 15


class SpeechError(Exception):
    """A speech problem, explained for the operator."""


@dataclass(frozen=True)
class Utterance:
    """A stretch of speech between two pauses."""

    start: int  # samples since listening started
    samples: np.ndarray

    def ms_at(self, sample: int | None) -> int:
        """The time of a sample in this utterance, or of its end, since listening started."""
        after = len(self.samples) if sample is None else sample
        return (self.start + after) * 1000 // SAMPLE_RATE


@dataclass(frozen=True)
class Line:
    """Text in one language. A new line starts where the speaker changes language."""

    text: str
    language: Language
    start: int = 0  # samples since the utterance started
    end: int | None = None  # empty means the end of the utterance
    # How sure the language is, from 0.5 to 1. Empty when the operator chose the language.
    confidence: float | None = None


@dataclass(frozen=True)
class Heard:
    lines: tuple[Line, ...] = ()
    # True when there was speech, but the text for it could not be trusted and was removed.
    left_out: bool = False


@dataclass(frozen=True)
class Letters:
    """What the Kiswahili model wrote, sound by sound."""

    text: str
    words: list[Word]
    # The other letters it thought of, for app/speech/spelling.py. Empty when they are not known.
    moments: list[Moment] = field(default_factory=list)


def one_line(text: str, language: Language) -> Heard:
    return Heard((Line(text, language),) if text else ())


def to_words(letters: list[str], times: list[float]) -> list[Word]:
    """Joins the single letters that the Kiswahili model writes into words with times."""
    words, current = [], ""
    start = end = 0.0
    for letter, time in zip([*letters, " "], [*times, 0.0], strict=True):
        if letter.startswith("<"):
            continue  # "<unk>", which is not a letter
        if letter.strip():
            start = start if current else time
            current, end = current + letter, time
        elif current:
            words.append(Word(current, start, end))
            current = ""
    return words


def plain(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", "", text.lower().replace("-", " ")).split())


def without_vowels(text: str) -> float:
    """The share of words that have no vowel. Real English and Kiswahili have almost none."""
    words = plain(text).split()
    return sum(not re.search("[aeiouy0-9]", word) for word in words) / max(1, len(words))


def suspicious(text: str, seconds: float) -> bool:
    """True when the Kiswahili model may have missed letters, so it should try again."""
    letters = plain(text).replace(" ", "")
    vowels = sum(letter in "aeiou" for letter in letters)
    return (
        len(letters) < SLOWEST_LETTERS * seconds
        or vowels < 0.34 * len(letters)
        or without_vowels(text) > 0.15
    )


def readable(text: str) -> bool:
    """False for text such as "v wdm w", which has no real words to show."""
    has_word = re.search(r"\b(?=\w*[aeiouy])\w{2,}|[0-9]", plain(text))
    return bool(has_word) and without_vowels(text) < 0.5


def sounds_kiswahili(text: str) -> bool:
    """Judges from the spelling. Both models write down Kiswahili roughly as it sounds."""
    return sum(evidence(word) for word in plain(text).split()) > 0


def louder(samples: np.ndarray) -> np.ndarray:
    loudness, peak = float(np.sqrt(np.mean(samples**2))), float(np.abs(samples).max())
    if not peak or loudness >= LOUDNESS:
        return samples
    return samples * max(1.0, min(LOUDNESS / loudness, LOUDEST / peak))


def read_pcm(data: bytes) -> np.ndarray:
    """The dashboard sends 16-bit numbers. The models want values between -1 and 1."""
    return np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768


def read_wav(path: Path) -> np.ndarray:
    with wave.open(str(path)) as file:
        if (file.getframerate(), file.getnchannels(), file.getsampwidth()) != (SAMPLE_RATE, 1, 2):
            raise ValueError(f"{path} is not 16 kHz, 16-bit, single-channel audio")
        return read_pcm(file.readframes(file.getnframes()))


def clean(text: str) -> str:
    return " ".join(NOT_SPEECH.sub(" ", text).split())


def spoken(listen: Listen) -> tuple[Language, ...]:
    """The languages whose models are needed."""
    return ("en", "sw") if listen in ("auto", "sheng") else (listen,)


def load_library() -> Any:
    # Loaded only when needed, so the rest of SautiNexa works even if this library does not.
    try:
        import sherpa_onnx
    except ImportError as error:
        raise SpeechError(
            f"The speech library did not load. Close SautiNexa and {HOW_TO_REPAIR}. "
            f"Details: {error}"
        ) from error
    return sherpa_onnx


class Splitter:
    """Cuts live audio at the pauses, so that no word is cut in half or heard twice."""

    WINDOW = 512  # samples per check, fixed by the voice detector
    AIM_SECONDS = 10  # past this, settle for a shorter pause
    LIMIT_SECONDS = 25  # past this, cut anyway, because the models get worse with longer sound
    MARGIN = SAMPLE_RATE // 5  # extra sound kept on each side, so that soft first words survive
    # The models mishear very short pieces, so one waits a moment to be joined to the next.
    SHORT = 3 * SAMPLE_RATE
    JOIN_WITHIN = 3 * SAMPLE_RATE // 2
    LONGEST = 28 * SAMPLE_RATE
    KEEP = 40 * SAMPLE_RATE  # recent sound that is kept, to take the margins from

    def __init__(self, model_path: Path) -> None:
        sherpa = load_library()
        silero = sherpa.SileroVadModelConfig(
            model=str(model_path),
            threshold=0.3,  # lower than usual: missing words is worse than checking some noise
            min_silence_duration=0.5,
            max_speech_duration=self.AIM_SECONDS,
        )
        config = sherpa.VadModelConfig(silero_vad=silero, sample_rate=SAMPLE_RATE)
        self._detector = sherpa.VoiceActivityDetector(config, buffer_size_in_seconds=60)
        self._waiting = np.empty(0, dtype=np.float32)
        self._speech_samples = 0
        self._recent = np.empty(0, dtype=np.float32)
        self._recent_start = 0  # samples since listening started
        self._last_end = 0
        self._position = 0
        self._held: tuple[int, int] | None = None  # start and end of a short piece

    @property
    def speaking(self) -> bool:
        return self._detector.is_speech_detected()

    def feed(self, samples: np.ndarray) -> list[Utterance]:
        self._recent = np.concatenate([self._recent, samples])
        audio = np.concatenate([self._waiting, samples])
        end = len(audio) - len(audio) % self.WINDOW
        found = []
        for start in range(0, end, self.WINDOW):
            self._detector.accept_waveform(audio[start : start + self.WINDOW])
            self._position += self.WINDOW
            self._speech_samples = self._speech_samples + self.WINDOW if self.speaking else 0
            if self._speech_samples >= self.LIMIT_SECONDS * SAMPLE_RATE:
                self._detector.flush()
                self._speech_samples = 0
            found += self._take()
        self._waiting = audio[end:]
        extra = max(0, len(self._recent) - self.KEEP)
        self._recent = self._recent[extra:]
        self._recent_start += extra
        return found

    def finish(self) -> list[Utterance]:
        """Call once at the end, to get the last words."""
        if len(self._waiting):
            padding = np.zeros(self.WINDOW - len(self._waiting), dtype=np.float32)
            self._detector.accept_waveform(np.concatenate([self._waiting, padding]))
            self._waiting = self._waiting[:0]
        self._detector.flush()
        return self._take() + self._release()

    def _take(self) -> list[Utterance]:
        found = []
        while not self._detector.empty():
            segment = self._detector.front
            start, end = segment.start, segment.start + len(segment.samples)
            self._detector.pop()
            if self._held:
                near = start - self._held[1] <= self.JOIN_WITHIN
                if near and end - self._held[0] <= self.LONGEST:
                    start = self._held[0]
                    self._held = None
                else:
                    found += self._release()
            self._held = (start, end)
            if end - start >= self.SHORT:
                found += self._release()
        waited = self._held and self._position - self._held[1] > self.JOIN_WITHIN
        if waited and not self.speaking:
            found += self._release()
        return found

    def _release(self) -> list[Utterance]:
        if not self._held:
            return []
        speech_start, speech_end = self._held
        self._held = None
        start = max(speech_start - self.MARGIN, self._last_end, self._recent_start)
        samples = self._recent[start - self._recent_start :][: speech_end + self.MARGIN - start]
        self._last_end = speech_end
        return [Utterance(start, samples.copy())]


class KiswahiliModel:
    """Runs the Kiswahili model without sherpa-onnx, which only gives the best letter each time."""

    NOTHING = (0, 1, 2, 3)  # the tokens that are not letters

    def __init__(self, folder: Path, threads: int) -> None:
        import onnxruntime  # loaded only when needed, like the speech library

        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = threads
        self._session = onnxruntime.InferenceSession(
            str(folder / "model.int8.onnx"), options, providers=["CPUExecutionProvider"]
        )
        lines = (folder / "tokens.txt").read_text(encoding="utf-8").split("\n")
        self.letters = [line.rpartition(" ")[0] or " " for line in lines if line]
        self.words = WordList()
        self.words_with_sheng = WithSheng(self.words, sheng_words())
        self.writer = Writer()

    def hear(self, samples: np.ndarray) -> list[Moment]:
        spread = np.sqrt(samples.var() + 1e-5)
        sound = ((samples - samples.mean()) / spread).astype(np.float32)
        [scores] = self._session.run(None, {self._session.get_inputs()[0].name: sound[None]})
        return likely_letters(scores[0], self.NOTHING)

    def best_letters(self, moments: list[Moment]) -> tuple[list[str], list[float]]:
        """The most likely letter of each moment, with its time in seconds."""
        letters, times, last = [], [], self.NOTHING[0]
        for number, moment in enumerate(moments):
            letter = max(moment, key=lambda one: one[1])[0]
            if letter not in (last, *self.NOTHING):
                letters.append(self.letters[letter])
                times.append(number * MOMENT)
            last = letter
        return letters, times


class SpeechEngine:
    """Loads each model the first time it is needed, then keeps it in memory."""

    def __init__(self, settings: Settings) -> None:
        self._models_dir = settings.models_dir
        self._models = {
            "en": ENGLISH_MODEL,
            "sw": KISWAHILI_MODEL,
        }
        self._recognisers: dict[str, Any] = {}
        self._example = read_wav(EXAMPLE)
        self._lock = threading.Lock()

    def unload(self) -> None:
        """Lets go of the model files, so they can be replaced. The next use loads them again."""
        with self._lock:
            self._recognisers.clear()

    def model_name(self, listen: Listen) -> str:
        languages = spoken(listen)
        return "+".join(self._models[language].name for language in languages)

    def installed(self, listen: Listen) -> bool:
        # English also needs the Kiswahili model, to check text that does not look English.
        needed = {VOICE_DETECTOR, self._models[spoken(listen)[0]], KISWAHILI_MODEL}
        return all(model.installed(self._models_dir) for model in needed)

    def load(self, listen: Listen) -> None:
        for language in spoken(listen):
            self._load(language)

    def _load(self, language: Language) -> None:
        with self._lock:
            if language in self._recognisers:
                return
            if not self.installed(language):
                raise SpeechError(
                    "The speech models are not installed. Open Settings at the top of the "
                    "page, and press Download beside each missing one."
                )
            try:
                self._recognisers[language] = self._create(language)
            except (RuntimeError, ValueError, OSError) as error:
                raise SpeechError(f"The speech model could not be opened: {error}") from error

    def _create(self, language: Language) -> Any:
        recogniser = load_library().OfflineRecognizer
        folder = self._models[language].folder(self._models_dir)
        # Leave half of the processor for the dashboard and the projector.
        threads = max(1, min(4, (os.cpu_count() or 2) // 2))
        if language == "sw":
            try:
                return KiswahiliModel(folder, threads)
            except Exception:
                # Kiswahili still works without the word list, with more mistakes.
                logger.exception("Kiswahili words cannot be checked on this computer")
            return recogniser.from_omnilingual_asr_ctc(
                model=str(folder / "model.int8.onnx"),
                tokens=str(folder / "tokens.txt"),
                num_threads=threads,
            )
        return recogniser.from_transducer(
            encoder=str(folder / "encoder.int8.onnx"),
            decoder=str(folder / "decoder.int8.onnx"),
            joiner=str(folder / "joiner.int8.onnx"),
            tokens=str(folder / "tokens.txt"),
            num_threads=threads,
            model_type="nemo_transducer",
        )

    def splitter(self) -> Splitter:
        return Splitter(VOICE_DETECTOR.folder(self._models_dir) / VOICE_DETECTOR.files[0])

    def transcribe(
        self, samples: np.ndarray, listen: Listen, previous: Language | None = None
    ) -> Heard:
        """Pass the language of the line before as previous. It helps with very short phrases."""
        if listen in ("auto", "sheng"):
            return self._transcribe_either(samples, previous, sheng=listen == "sheng")
        if listen == "sw":
            heard = self._hear_letters(samples)
            if not readable(heard.text):
                return Heard(left_out=bool(heard.text))
            return one_line(self._real_words(heard.moments, heard.text), "sw")

        # Given Kiswahili, the English model writes nothing, or nonsense that is spelled like it.
        text = self._hear_english(samples)
        if text and not sounds_kiswahili(text):
            return one_line(text, "en")
        self.load("sw")
        if sounds_kiswahili(self._hear_letters(samples).text):
            return Heard(left_out=True)
        return one_line(text, "en")

    def _transcribe_either(
        self, samples: np.ndarray, previous: Language | None, sheng: bool = False
    ) -> Heard:
        """The Kiswahili model listens to everything, and the English model writes its parts."""
        heard = self._hear_letters(samples)
        if not readable(heard.text):
            return Heard(left_out=bool(heard.text))
        spans = find_languages(heard.words, previous, sheng_words() if sheng else ())
        # Cut halfway between the last word in one language and the first in the next.
        cuts = [
            int((before.words[-1].end + after.words[0].start) / 2 * SAMPLE_RATE)
            for before, after in itertools.pairwise(spans)
        ]

        def moment(sample: int) -> int | None:
            # The last letters can come a little after the end of the sound.
            return None if sample == len(samples) else round(sample / SAMPLE_RATE / MOMENT)

        lines = []
        for span, start, end in zip(spans, [0, *cuts], [*cuts, len(samples)], strict=True):
            if start == end:
                continue  # words that the model placed after the end of the sound
            text = span.text
            if span.language == "en":
                text = f"{text[0].upper()}{text[1:]}."  # this model writes small letters only
                english = self._hear_english(samples[start:end])
                # It writes better English, but sometimes misses words in unclear sound.
                if len(plain(english).split()) >= len(span.words) / 2:
                    text = english
            elif span.language == "sw":
                text = self._real_words(heard.moments[moment(start) : moment(end)], text, sheng)
            if readable(text):
                lines.append(Line(text, span.language, start, end, span.confidence))
        return Heard(tuple(lines), left_out=not lines)

    def _hear_english(self, samples: np.ndarray) -> str:
        text = clean(self._decode(louder(samples), "en").text)
        return text if plain(text) else ""

    def _real_words(self, moments: list[Moment], heard: str, sheng: bool = False) -> str:
        """What was heard, with real Kiswahili words where possible, and with punctuation."""
        if not moments:
            return heard  # the words cannot be checked on this computer
        model = self._recognisers["sw"]
        words = model.words_with_sheng if sheng else model.words
        text = mend(spell(moments, model.letters, words), words)
        return model.writer.write(text if readable(text) else heard)

    def join(self, before: str, after: str) -> tuple[str, str]:
        """Two Kiswahili lines with only a short pause between, as one text would be written."""
        model = self._recognisers.get("sw")
        if not isinstance(model, KiswahiliModel):
            return before, after
        return model.writer.join(before, after, model.words)

    def _hear_letters(self, samples: np.ndarray) -> Letters:
        """What the Kiswahili model hears. It spells English too, though less well.

        In a noisy or echoing room, this model sometimes takes the speech for a language with
        another alphabet, such as Arabic or Telugu. Only Latin letters are allowed, so what is
        left has few vowels or is almost empty. Hearing clear Kiswahili first usually cures that.
        """
        seconds = len(samples) / SAMPLE_RATE
        first = self._listen_for_letters(samples)
        if not suspicious(first.text, seconds):
            return first
        loudness = np.sqrt(np.mean(samples**2) / np.mean(self._example**2))
        example = np.concatenate([self._example * loudness, QUIET])
        second = self._listen_for_letters(np.concatenate([example, samples]), skip=len(example))

        def letters_in_words(heard: Letters) -> int:
            return sum(len(word) for word in plain(heard.text).split() if not without_vowels(word))

        return max(first, second, key=letters_in_words)

    def _listen_for_letters(self, samples: np.ndarray, skip: int = 0) -> Letters:
        """Leaves out what was said in the first samples, as many as skip."""
        model, moments = self._recognisers["sw"], []
        if isinstance(model, KiswahiliModel):
            moments = model.hear(np.concatenate([QUIET, samples, QUIET]))
            letters, times = model.best_letters(moments)
            moments = moments[round((len(QUIET) + skip) / SAMPLE_RATE / MOMENT) :]
        else:
            result = self._decode(samples, "sw")
            letters, times = result.tokens, result.timestamps
        before, last = (len(QUIET) + skip) / SAMPLE_RATE, (len(samples) - skip) / SAMPLE_RATE
        times = [time - before for time in times]
        words = [
            Word(word.text, min(max(word.start, 0.0), last), min(max(word.end, 0.0), last))
            for word in to_words(letters, times)
            if not skip or word.start >= -len(QUIET) / SAMPLE_RATE / 2
        ]
        text = clean(" ".join(word.text for word in words))
        return Letters(text if plain(text) else "", words, moments)

    def _decode(self, samples: np.ndarray, language: Language) -> Any:
        recogniser = self._recognisers[language]
        stream = recogniser.create_stream()
        stream.accept_waveform(SAMPLE_RATE, np.concatenate([QUIET, samples, QUIET]))
        recogniser.decode_stream(stream)
        return stream.result
