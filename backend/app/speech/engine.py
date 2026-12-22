"""Finds speech in the audio and turns it into text, using models on this computer."""

import os
import re
import threading
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np

from app.config import Settings
from app.speech.models import ENGLISH_MODELS, KISWAHILI_MODEL, VOICE_DETECTOR

SAMPLE_RATE = 16_000
Language = Literal["en", "sw"]

# Whisper describes sounds that are not speech, such as "[MUSIC]" or "(water running)".
NOT_SPEECH = re.compile(r"\[[^\]]*\]|\([^)]*\)|[♪♫]")


class SpeechError(Exception):
    """A speech problem, explained for the operator."""


@dataclass(frozen=True)
class Utterance:
    """A stretch of speech between two pauses."""

    start: int  # samples since listening started
    samples: np.ndarray

    @property
    def start_ms(self) -> int:
        return self.start * 1000 // SAMPLE_RATE

    @property
    def end_ms(self) -> int:
        return (self.start + len(self.samples)) * 1000 // SAMPLE_RATE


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
        self._lock = threading.Lock()

    def model_name(self, language: Language) -> str:
        return self._models[language].name

    def installed(self, language: Language) -> bool:
        return all(m.installed(self._models_dir) for m in (VOICE_DETECTOR, self._models[language]))

    def load(self, language: Language) -> None:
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
        return recogniser.from_whisper(
            encoder=str(folder / encoder),
            decoder=str(folder / decoder),
            tokens=str(folder / tokens),
            language="en",
            num_threads=threads,
        )

    def splitter(self) -> Splitter:
        return Splitter(VOICE_DETECTOR.folder(self._models_dir) / VOICE_DETECTOR.files[0])

    def transcribe(self, samples: np.ndarray, language: Language) -> str:
        recogniser = self._recognisers[language]
        stream = recogniser.create_stream()
        stream.accept_waveform(SAMPLE_RATE, samples)
        recogniser.decode_stream(stream)
        return clean(stream.result.text)
