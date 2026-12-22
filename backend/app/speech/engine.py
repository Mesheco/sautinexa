"""Finds speech in the audio and turns it into text, using models on this computer."""

import itertools
import os
import re
import threading
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from app.config import Settings
from app.speech.language import Language, Listen, Word, find_languages
from app.speech.models import ENGLISH_MODELS, KISWAHILI_MODEL, VOICE_DETECTOR

SAMPLE_RATE = 16_000
# Both models often miss words, or write nothing, when a sound starts or ends in the middle of
# speech. A little silence added on each side prevents most of that.
QUIET = np.zeros(SAMPLE_RATE // 4, dtype=np.float32)

# Whisper describes sounds that are not speech, such as "[MUSIC]" or "(water running)".
# The Kiswahili model writes "<unk>" for a sound it has no letter for.
NOT_SPEECH = re.compile(r"\[[^\]]*\]|\([^)]*\)|<[^>]*>|[♪♫]")


# A phrase of up to 12 words, said at least three times in a row.
REPEATED = re.compile(r"\b(\w+(?: \w+){0,11}?)(?: \1\b){2,}")
FASTEST_SPEECH = 4.5  # words a second, for as long as a whole utterance

# Small words that nearly every Kiswahili sentence uses. Left out: any that are English words too.
KISWAHILI_WORDS = frozenset(
    "na ya wa kwa ni za la cha vya katika kama hii hiyo hayo huu huo hizi hizo hili hilo hiki "
    "hicho wale yale ile zile wake yake zake lake chake wao yao zao wetu yetu yangu yako kuwa "
    "kila lakini pia sana zaidi hata tu baada kabla ambayo ambao ambaye wakati watu mtu mungu "
    "bwana yesu sisi mimi wewe yeye leo sasa ndiyo hapana kitabu sura mstari".split()
)


# Clear Kiswahili, played to the model before sound that it wrote badly. See _hear_letters.
EXAMPLE = Path(__file__).with_name("kiswahili_example.wav")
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


def agreement(first: str, second: str) -> float:
    """How alike two transcripts sound on paper: 1 is the same letters, 0 is nothing alike."""
    a, b = plain(first).replace(" ", ""), plain(second).replace(" ", "")
    if not a or not b:
        return 0.0
    row = list(range(len(b) + 1))
    for i, letter in enumerate(a, 1):
        previous, row[0] = row[0], i
        for j, other in enumerate(b, 1):
            change = previous + (letter != other)
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, change)
    return 1 - row[-1] / max(len(a), len(b))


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


def looks_kiswahili(text: str) -> bool:
    words = plain(text).split()
    return sum(word in KISWAHILI_WORDS for word in words) >= max(1, len(words) / 8)


def believable(text: str, second_opinion: str, seconds: float) -> bool:
    """Checks suspicious English against the other model, which cannot invent whole sentences.

    An unusual accent also looks suspicious, so text is refused only for a clear reason.
    """
    if agreement(text, second_opinion) >= 0.5:
        return True
    words = plain(text)
    too_fast = len(words.split()) / seconds > FASTEST_SPEECH
    return not (looks_kiswahili(second_opinion) or (REPEATED.search(words) and too_fast))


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


def load_library() -> Any:
    # Loaded only when needed, so the rest of SautiNexa works even if this library does not.
    try:
        import sherpa_onnx
    except ImportError as error:
        raise SpeechError(
            f"The speech library did not load. Run .\\scripts\\setup.ps1 again. Details: {error}"
        ) from error
    return sherpa_onnx


class Splitter:
    """Cuts live audio at the pauses, so that no word is cut in half or heard twice."""

    WINDOW = 512  # samples per check, fixed by the voice detector
    AIM_SECONDS = 10  # past this, settle for a shorter pause
    LIMIT_SECONDS = 25  # past this, cut anyway: Whisper cannot take more than 30 seconds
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


class SpeechEngine:
    """Loads each model the first time it is needed, then keeps it in memory."""

    def __init__(self, settings: Settings) -> None:
        self._models_dir = settings.models_dir
        self._models = {
            "en": ENGLISH_MODELS[settings.english_model],
            "sw": KISWAHILI_MODEL,
        }
        self._recognisers: dict[str, Any] = {}
        self._language_detector: Any = None
        self._example = read_wav(EXAMPLE)
        self._lock = threading.Lock()

    def model_name(self, listen: Listen) -> str:
        languages = ("en", "sw") if listen == "auto" else (listen,)
        return "+".join(self._models[language].name for language in languages)

    def installed(self, listen: Listen) -> bool:
        # English also needs the Kiswahili model, to check suspicious text.
        spoken = self._models["en" if listen == "auto" else listen]
        needed = {VOICE_DETECTOR, spoken, KISWAHILI_MODEL}
        return all(model.installed(self._models_dir) for model in needed)

    def load(self, listen: Listen) -> None:
        for language in ("en", "sw") if listen == "auto" else (listen,):
            self._load(language)

    def _load(self, language: Language) -> None:
        with self._lock:
            if language in self._recognisers:
                return
            if not self.installed(language):
                raise SpeechError(
                    "The speech models are not installed yet. Close SautiNexa and run "
                    ".\\scripts\\setup.ps1, which downloads them."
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
            return recogniser.from_omnilingual_asr_ctc(
                model=str(folder / "model.int8.onnx"),
                tokens=str(folder / "tokens.txt"),
                num_threads=threads,
            )
        encoder, decoder, tokens, _ = self._models[language].files
        sherpa = load_library()
        detector = sherpa.SpokenLanguageIdentificationConfig(
            whisper=sherpa.SpokenLanguageIdentificationWhisperConfig(
                encoder=str(folder / encoder), decoder=str(folder / decoder)
            ),
            num_threads=threads,
        )
        self._language_detector = sherpa.SpokenLanguageIdentification(detector)
        return recogniser.from_whisper(
            encoder=str(folder / encoder),
            decoder=str(folder / decoder),
            tokens=str(folder / tokens),
            language="en",
            num_threads=threads,
        )

    def splitter(self) -> Splitter:
        return Splitter(VOICE_DETECTOR.folder(self._models_dir) / VOICE_DETECTOR.files[0])

    def transcribe(
        self, samples: np.ndarray, listen: Listen, previous: Language | None = None
    ) -> Heard:
        """Pass the language of the line before as previous. It helps with very short phrases."""
        if listen == "auto":
            return self._transcribe_either(samples, previous)
        if listen == "sw":
            text = self._hear_letters(samples)[0]
            return one_line(text, "sw") if readable(text) else Heard(left_out=bool(text))

        # Whisper turns every sound into fluent English. Given Kiswahili, it invents sentences or
        # repeats one over and over. Real repetition is common in sermons, so repeated text is
        # only a reason to check, never a reason to remove.
        text = self._hear_english(samples)
        if self._sounds_english(samples) and not REPEATED.search(plain(text)):
            return one_line(text, "en")
        self.load("sw")
        second_opinion = self._hear_letters(samples)[0]
        if not text:
            return Heard(left_out=looks_kiswahili(second_opinion))
        if believable(text, second_opinion, len(samples) / SAMPLE_RATE):
            return one_line(text, "en")
        return Heard(left_out=True)

    def _transcribe_either(self, samples: np.ndarray, previous: Language | None) -> Heard:
        """The Kiswahili model listens to everything, and Whisper writes the English parts."""
        heard, words = self._hear_letters(samples)
        if not readable(heard):
            return Heard(left_out=bool(heard))
        spans = find_languages(words, previous)
        # Cut halfway between the last word in one language and the first in the next.
        cuts = [
            int((before.words[-1].end + after.words[0].start) / 2 * SAMPLE_RATE)
            for before, after in itertools.pairwise(spans)
        ]
        lines = []
        for span, start, end in zip(spans, [0, *cuts], [*cuts, len(samples)], strict=True):
            if start == end:
                continue  # words that the model placed after the end of the sound
            text = span.text
            if span.language == "en":
                english = self._hear_english(samples[start:end])
                # Whisper writes better English, but sometimes stops early or makes things up.
                complete = len(plain(english).split()) >= len(span.words) / 2
                if complete and believable(english, text, (end - start) / SAMPLE_RATE):
                    text = english
            if readable(text):
                lines.append(Line(text, span.language, start, end, span.confidence))
        return Heard(tuple(lines), left_out=not lines)

    def _sounds_english(self, samples: np.ndarray) -> bool:
        stream = self._language_detector.create_stream()
        stream.accept_waveform(SAMPLE_RATE, samples)
        return self._language_detector.compute(stream) == "en"

    def _hear_english(self, samples: np.ndarray) -> str:
        text = clean(self._decode(samples, "en").text)
        return text if plain(text) else ""  # Whisper sometimes writes only a stray bracket

    def _hear_letters(self, samples: np.ndarray) -> tuple[str, list[Word]]:
        """What the Kiswahili model hears. It spells English too, though less well.

        In a noisy or echoing room, this model sometimes takes the speech for a language with
        another alphabet, such as Arabic or Telugu. Only Latin letters are allowed, so what is
        left has few vowels or is almost empty. Hearing clear Kiswahili first usually cures that.
        """
        seconds = len(samples) / SAMPLE_RATE
        first = self._listen_for_letters(samples)
        if not suspicious(first[0], seconds):
            return first
        loudness = np.sqrt(np.mean(samples**2) / np.mean(self._example**2))
        example = np.concatenate([self._example * loudness, QUIET])
        second = self._listen_for_letters(np.concatenate([example, samples]), skip=len(example))

        def letters_in_words(heard: tuple[str, list[Word]]) -> int:
            return sum(len(word) for word in plain(heard[0]).split() if not without_vowels(word))

        return max(first, second, key=letters_in_words)

    def _listen_for_letters(self, samples: np.ndarray, skip: int = 0) -> tuple[str, list[Word]]:
        """Leaves out what was said in the first samples, as many as skip."""
        result = self._decode(samples, "sw")
        before, last = (len(QUIET) + skip) / SAMPLE_RATE, (len(samples) - skip) / SAMPLE_RATE
        times = [time - before for time in result.timestamps]
        words = [
            Word(word.text, min(max(word.start, 0.0), last), min(max(word.end, 0.0), last))
            for word in to_words(result.tokens, times)
            if not skip or word.start >= -len(QUIET) / SAMPLE_RATE / 2
        ]
        text = clean(" ".join(word.text for word in words))
        return (text if plain(text) else ""), words

    def _decode(self, samples: np.ndarray, language: Language) -> Any:
        recogniser = self._recognisers[language]
        stream = recogniser.create_stream()
        stream.accept_waveform(SAMPLE_RATE, np.concatenate([QUIET, samples, QUIET]))
        recogniser.decode_stream(stream)
        return stream.result
