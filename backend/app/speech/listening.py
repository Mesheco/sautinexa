"""One run of listening: audio goes in, and saved lines of text come out."""

import logging
import queue
import threading
import time
from collections.abc import Callable
from typing import Any

from app.speech.engine import SAMPLE_RATE, Line, SpeechEngine, Utterance, read_pcm
from app.speech.language import Language, Listen

logger = logging.getLogger(__name__)

Notify = Callable[[dict[str, Any]], None]


class Listening:
    """Works in its own thread, so slow speech recognition never blocks incoming audio.

    If the computer cannot keep up, audio waits in a queue. Nothing is dropped.
    """

    def __init__(
        self,
        engine: SpeechEngine,
        listen: Listen,
        save: Callable[[Utterance, Line], dict[str, Any]],
        notify: Notify,
        find_scripture: Callable[[dict[str, Any]], list[dict[str, Any]]] = lambda line: [],
    ) -> None:
        self._engine = engine
        self._listen = listen
        self._previous: Language | None = None  # the language of the last line
        self._save = save
        self._notify = notify
        self._find_scripture = find_scripture
        self._audio: queue.Queue[bytes | None] = queue.Queue()
        self._received = 0  # samples
        self._handled = 0
        self._thread = threading.Thread(target=self._run, name="listening")

    def start(self) -> None:
        self._thread.start()

    def add(self, data: bytes) -> None:
        self._received += len(data) // 2
        self._audio.put(data)

    def finish(self) -> None:
        """No more audio is coming. The thread ends after the waiting audio is transcribed."""
        self._audio.put(None)

    def _run(self) -> None:
        try:
            splitter = self._engine.splitter()
            last_status = 0.0
            while (data := self._audio.get()) is not None:
                utterances = splitter.feed(read_pcm(data))
                self._transcribe(utterances)
                self._handled += len(data) // 2
                if utterances or time.monotonic() - last_status > 0.5:
                    last_status = time.monotonic()
                    self._notify({"type": "status", "speaking": splitter.speaking, **self._delay()})
            self._transcribe(splitter.finish())
            self._notify({"type": "done"})
        except Exception:
            logger.exception("Listening stopped because of an error")
            self._notify(
                {
                    "type": "error",
                    "message": "Transcription stopped because of an error. Earlier lines are "
                    "saved. The details are in the PowerShell window.",
                }
            )

    def _delay(self) -> dict[str, float]:
        return {"behind_seconds": round((self._received - self._handled) / SAMPLE_RATE, 1)}

    def _transcribe(self, utterances: list[Utterance]) -> None:
        for utterance in utterances:
            heard = self._engine.transcribe(utterance.samples, self._listen, self._previous)
            for line in heard.lines:
                self._previous = line.language
                saved = self._save(utterance, line)
                self._notify({"type": "line", "line": saved})
                self._report_scripture(saved)
            if heard.left_out:
                self._notify({"type": "left_out"})

    def _report_scripture(self, line: dict[str, Any]) -> None:
        try:
            for detection in self._find_scripture(line):
                self._notify({"type": "scripture", "detection": detection})
        except Exception:
            # The transcript matters more, so it carries on.
            logger.exception("Scripture could not be checked in this line")
