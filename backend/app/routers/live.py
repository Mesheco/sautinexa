"""The live connection that brings sound from the microphone, and sends back what was heard."""

import asyncio
import logging
from collections.abc import Callable
from typing import Any, Protocol

from fastapi import WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from app.access.rules import from_our_page
from app.speech.engine import Line, SpeechError, Utterance
from app.speech.language import Listen
from app.speech.listening import Listening, Measured

logger = logging.getLogger(__name__)


class Run(Protocol):
    """What happens with the words. All of it runs in the listening thread."""

    def save(self, utterance: Utterance, line: Line) -> dict[str, Any]: ...

    def change(self, line: dict[str, Any], text: str) -> dict[str, Any] | None:
        """Writes the end of a saved line differently, unless a person changed or deleted it."""

    def find_scripture(self, line: dict[str, Any]) -> list[dict[str, Any]]: ...

    def end(self, measured: Measured) -> list[dict[str, Any]]:
        """Called once, also after an error. May return messages to send before the last one."""


async def follow(websocket: WebSocket, language: Listen, begin: Callable[[], Run]) -> None:
    """The dashboard sends 16 kHz, 16-bit audio, then the word "stop".

    SautiNexa answers with JSON messages: ready, status, line, line_changed, scripture,
    left_out, result, done or error.
    """
    if not from_our_page(websocket):
        await websocket.close(1008)
        return
    await websocket.accept()
    state = websocket.app.state

    if not state.listening_lock.acquire(blocking=False):
        await refuse(websocket, "SautiNexa is already listening, or finishing the last recording.")
        return
    try:
        await run_in_threadpool(state.speech.load, language)
        run = await run_in_threadpool(begin)
    except SpeechError as error:
        state.listening_lock.release()
        await refuse(websocket, str(error))
        return
    except BaseException:
        state.listening_lock.release()
        raise

    loop = asyncio.get_running_loop()
    messages: asyncio.Queue[dict[str, Any]] = asyncio.Queue()

    def send(message: dict[str, Any]) -> None:
        if not loop.is_closed():
            loop.call_soon_threadsafe(messages.put_nowait, message)

    def notify(message: dict[str, Any]) -> None:
        # Runs in the listening thread. If the page was closed, the words are still saved.
        if message["type"] in ("done", "error"):
            try:
                for last in run.end(listening.measured()):
                    send(last)
            except Exception:
                logger.exception("The end of listening could not be saved")
            finally:
                state.listening_lock.release()
        send(message)

    listening = Listening(state.speech, language, run.save, run.change, notify, run.find_scripture)
    listening.start()
    sender = asyncio.create_task(send_messages(websocket, messages))
    try:
        messages.put_nowait({"type": "ready"})
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect" or message.get("text") == "stop":
                break
            if data := message.get("bytes"):
                listening.add(data)
    finally:
        listening.finish()
    await sender


async def refuse(websocket: WebSocket, reason: str) -> None:
    await websocket.send_json({"type": "error", "message": reason})
    await websocket.close()


async def send_messages(websocket: WebSocket, messages: asyncio.Queue[dict[str, Any]]) -> None:
    try:
        while True:
            message = await messages.get()
            await websocket.send_json(message)
            if message["type"] in ("done", "error"):
                await websocket.close()
                return
    except (WebSocketDisconnect, RuntimeError):
        return  # the page was closed
