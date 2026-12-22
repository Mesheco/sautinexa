"""Live listening over a WebSocket, and the transcripts that it saves."""

import asyncio
import logging
import uuid
from datetime import datetime, timedelta
from typing import Any, get_args

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.models import AudioSession, ScriptureDetection, Service, TranscriptSegment, utc_now
from app.routers.churches import CurrentService, DbSession
from app.routers.scripture import last_place, save_found, to_read
from app.schemas import SpeechStatus, TranscriptLine
from app.scripture.finder import ScriptureFinder
from app.speech.engine import Line, SpeechError, Utterance
from app.speech.language import Listen
from app.speech.listening import Listening

router = APIRouter(prefix="/api", tags=["transcripts"])
logger = logging.getLogger(__name__)
SERVICE = "/churches/{church_id}/services/{service_id}"

# Browsers let any website open a WebSocket to this computer, so check who is asking.
DASHBOARDS = {"http://127.0.0.1:5173", "http://localhost:5173"}


def to_line(segment: TranscriptSegment, audio: AudioSession) -> TranscriptLine:
    return TranscriptLine(
        id=segment.id,
        spoken_at=audio.started_at + timedelta(milliseconds=segment.start_ms),
        language=segment.language,
        language_confidence=segment.language_confidence,
        text=segment.text,
    )


@router.get("/speech")
def read_speech_status(request: Request) -> SpeechStatus:
    speech = request.app.state.speech
    return SpeechStatus(**{listen: speech.installed(listen) for listen in get_args(Listen)})


@router.get(f"{SERVICE}/transcript")
def read_transcript(service: CurrentService, session: DbSession) -> list[TranscriptLine]:
    query = (
        select(TranscriptSegment, AudioSession)
        .join(AudioSession, TranscriptSegment.audio_session_id == AudioSession.id)
        .where(AudioSession.service_id == service.id)
        .order_by(AudioSession.started_at, TranscriptSegment.start_ms)
    )
    return [to_line(segment, audio) for segment, audio in session.execute(query)]


@router.delete(f"{SERVICE}/transcript/{{line_id}}", status_code=204)
def delete_line(line_id: uuid.UUID, service: CurrentService, session: DbSession) -> None:
    """Removes a line for good. It must belong to this service."""
    segment = session.get(TranscriptSegment, line_id)
    if (
        segment is None
        or session.get_one(AudioSession, segment.audio_session_id).service_id != service.id
    ):
        raise HTTPException(404, "This line was already deleted")
    # Passages that were approved or rejected stay in the records. Waiting ones go with the line.
    session.execute(
        delete(ScriptureDetection).where(
            ScriptureDetection.segment_id == segment.id, ScriptureDetection.status == "pending"
        )
    )
    session.delete(segment)
    session.commit()


@router.websocket(f"{SERVICE}/listen")
async def listen(
    websocket: WebSocket, church_id: uuid.UUID, service_id: uuid.UUID, language: Listen
) -> None:
    """The dashboard sends 16 kHz, 16-bit audio, then the word "stop".

    SautiNexa answers with JSON messages: ready, status, line, scripture, left_out, done or
    error.
    """
    if websocket.headers.get("origin") not in DASHBOARDS:
        await websocket.close(1008)
        return
    await websocket.accept()
    state = websocket.app.state

    if not state.listening_lock.acquire(blocking=False):
        await refuse(websocket, "SautiNexa is already listening, or finishing the last recording.")
        return
    try:
        await run_in_threadpool(state.speech.load, language)
        audio = await run_in_threadpool(begin, state, church_id, service_id, language)
        if audio is None:
            raise SpeechError("Service not found")
        finder = await run_in_threadpool(open_finder, state, service_id)
    except SpeechError as error:
        state.listening_lock.release()
        await refuse(websocket, str(error))
        return
    except BaseException:
        state.listening_lock.release()
        raise

    loop = asyncio.get_running_loop()
    messages: asyncio.Queue[dict[str, Any]] = asyncio.Queue()

    def notify(message: dict[str, Any]) -> None:
        # Runs in the listening thread. If the page was closed, the words are still saved.
        if message["type"] in ("done", "error"):
            try:
                end(state, audio.id)
            finally:
                state.listening_lock.release()
        if not loop.is_closed():
            loop.call_soon_threadsafe(messages.put_nowait, message)

    def save(utterance: Utterance, line: Line) -> dict[str, Any]:
        with Session(state.engine) as session:
            segment = TranscriptSegment(
                audio_session_id=audio.id,
                start_ms=utterance.ms_at(line.start),
                end_ms=utterance.ms_at(line.end),
                text=line.text,
                language=line.language,
                language_confidence=line.confidence,
            )
            session.add(segment)
            session.commit()
            return to_line(segment, audio).model_dump(mode="json")

    def find_scripture(line: dict[str, Any]) -> list[dict[str, Any]]:
        if finder is None:
            return []
        with Session(state.engine) as session:
            saved = [
                save_found(
                    session,
                    service_id,
                    uuid.UUID(line["id"]),
                    datetime.fromisoformat(line["spoken_at"]),
                    line["language"],
                    found,
                )
                for found in finder.find(line["text"], line["language"])
            ]
            session.commit()
            return [to_read(session, one).model_dump(mode="json") for one in saved if one]

    listening = Listening(state.speech, language, save, notify, find_scripture)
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


def begin(
    state: Any, church_id: uuid.UUID, service_id: uuid.UUID, language: Listen
) -> AudioSession | None:
    with Session(state.engine, expire_on_commit=False) as session:
        service = session.get(Service, service_id)
        if service is None or service.church_id != church_id:
            return None
        audio = AudioSession(
            service_id=service.id, language=language, model=state.speech.model_name(language)
        )
        session.add(audio)
        session.commit()
        return audio


def open_finder(state: Any, service_id: uuid.UUID) -> ScriptureFinder | None:
    """Without it the transcript still works, so a problem here must not stop listening."""
    try:
        library = state.library.open()
        with Session(state.engine) as session:
            return ScriptureFinder(library, last_place(session, service_id))
    except Exception:
        logger.exception("Scripture cannot be detected")
        return None


def end(state: Any, audio_id: uuid.UUID) -> None:
    with Session(state.engine) as session:
        session.get_one(AudioSession, audio_id).ended_at = utc_now()
        session.commit()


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
