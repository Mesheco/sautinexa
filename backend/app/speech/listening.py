"""One run of listening: audio goes in, and saved lines of text come out."""

import logging
import queue
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any

from app.pilot.meter import Meter, Use
from app.speech.engine import SAMPLE_RATE, Line, SpeechEngine, Utterance, read_pcm
from app.speech.language import Language, Listen

PAUSE = 2.0  # seconds. After a longer one, a new line starts a new sentence

logger = logging.getLogger(__name__)

Notify = Callable[[dict[str, Any]], None]


@dataclass(frozen=True)
class Measured:
    """How well the computer kept up."""

    audio_seconds: float
    delays_ms: tuple[int, ...]  # from the end of each piece of speech until it was dealt with
    use: Use


class Listening:
    """Works in its own thread, so slow speech recognition never blocks incoming audio.

    If the computer cannot keep up, audio waits in a queue. Nothing is dropped.
    """

    def __init__(
        self,
        engine: SpeechEngine,
        listen: Listen,
        save: Callable[[Utterance, Line], dict[str, Any]],
        change: Callable[[dict[str, Any], str], dict[str, Any] | None],
        notify: Notify,
        find_scripture: Callable[[dict[str, Any]], list[dict[str, Any]]] = lambda line: [],
    ) -> None:
        self._engine = engine
        self._listen = listen
        self._previous: Language | None = None  # the language of the last line
        self._last: tuple[dict[str, Any], int] | None = None  # that line, and the sample it ended
        self._save = save
        self._change = change
        self._notify = notify
        self._find_scripture = find_scripture
        self._audio: queue.Queue[tuple[bytes, float] | None] = queue.Queue()
        # When each piece of sound arrived, with the number of samples until its end.
        self._arrivals: deque[tuple[int, float]] = deque()
        self._delays: list[int] = []
        self._meter = Meter()
        self._received = 0  # samples
        self._handled = 0
        self._thread = threading.Thread(target=self._run, name="listening")

    def start(self) -> None:
        self._thread.start()

    def add(self, data: bytes) -> None:
        self._received += len(data) // 2
        self._audio.put((data, time.monotonic()))

    def finish(self) -> None:
        """No more audio is coming. The thread ends after the waiting audio is transcribed."""
        self._audio.put(None)

    def measured(self) -> Measured:
        """Ask for it when listening has ended."""
        return Measured(
            round(self._handled / SAMPLE_RATE, 1), tuple(self._delays), self._meter.read()
        )

    def _run(self) -> None:
        try:
            splitter = self._engine.splitter()
            last_status = 0.0
            arrived = 0
            while (piece := self._audio.get()) is not None:
                data, at = piece
                arrived += len(data) // 2
                self._arrivals.append((arrived, at))
                utterances = splitter.feed(read_pcm(data))
                self._transcribe(utterances)
                self._handled = arrived
                if utterances or time.monotonic() - last_status > 0.5:
                    last_status = time.monotonic()
                    self._meter.look()
                    self._notify({"type": "status", "speaking": splitter.speaking, **self._delay()})
            self._transcribe(splitter.finish())
            self._notify({"type": "done"})
        except Exception:
            logger.exception("Listening stopped because of an error")
            self._notify(
                {
                    "type": "error",
                    "message": "Transcription stopped because of an error. Earlier lines are "
                    "saved. The details are in the black window.",
                }
            )

    def _delay(self) -> dict[str, float]:
        return {"behind_seconds": round((self._received - self._handled) / SAMPLE_RATE, 1)}

    def _transcribe(self, utterances: list[Utterance]) -> None:
        for utterance in utterances:
            heard = self._engine.transcribe(utterance.samples, self._listen, self._previous)
            for line in heard.lines:
                self._previous = line.language
                line = self._joined(utterance.start + line.start, line)
                saved = self._save(utterance, line)
                end = len(utterance.samples) if line.end is None else line.end
                self._last = saved, utterance.start + end
                self._notify({"type": "line", "line": saved})
                self._report_scripture(saved)
            if heard.left_out:
                self._notify({"type": "left_out"})
            self._note_delay(utterance.start + len(utterance.samples))

    def _joined(self, start: int, line: Line) -> Line:
        """A pause can come in the middle of a sentence. Then the line before is written again."""
        if self._last is None or line.language != "sw":
            return line
        last, end = self._last
        if last["language"] != "sw" or start - end > PAUSE * SAMPLE_RATE:
            return line
        before, after = self._engine.join(last["text"], line.text)
        if before != last["text"] and (changed := self._change(last, before)):
            self._notify({"type": "line_changed", "line": changed})
        return replace(line, text=after)

    def _note_delay(self, end: int) -> None:
        """How long ago the last sound of this speech came in."""
        while len(self._arrivals) > 1 and self._arrivals[0][0] < end:
            self._arrivals.popleft()
        self._delays.append(round(1000 * (time.monotonic() - self._arrivals[0][1])))

    def _report_scripture(self, line: dict[str, Any]) -> None:
        try:
            for detection in self._find_scripture(line):
                self._notify({"type": "scripture", "detection": detection})
        except Exception:
            # The transcript matters more, so it carries on.
            logger.exception("Scripture could not be checked in this line")
