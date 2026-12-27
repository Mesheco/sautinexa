"""Stand-ins for the microphone and the speech models."""

import time

import numpy as np

from app.speech.engine import Heard, SpeechError, Utterance, one_line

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

    def unload(self):
        self.unloaded = True

    def splitter(self):
        return FakeSplitter()

    def transcribe(self, samples, listen, previous=None):
        self.previous.append(previous)
        time.sleep(self.delay)
        text = next(self.texts)
        if isinstance(text, Exception):
            raise text
        return text if isinstance(text, Heard) else one_line(text, "sw" if listen == "sw" else "en")

    def join(self, before, after):
        """Says that a sentence goes on when the first line ends with "na."."""
        if before.endswith("na."):
            return before[:-1], after.lower()
        return before, after


def listen(client, service, language="en", headers=DASHBOARD):
    return client.websocket_connect(
        f"ws://localhost{service}/listen?language={language}", headers=headers
    )


def read_until_closed(socket):
    messages = []
    while not messages or messages[-1]["type"] not in ("done", "error"):
        messages.append(socket.receive_json())
    return messages
