"""Listening to a service, and the transcripts that it saves."""

import logging
import uuid
from dataclasses import asdict
from datetime import datetime, timedelta
from typing import Any, get_args

from fastapi import APIRouter, HTTPException, Request, WebSocket
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import APP_VERSION
from app.models import (
    AudioSession,
    ListeningMeasurement,
    ScriptureDetection,
    Service,
    TranscriptSegment,
    utc_now,
)
from app.routers.churches import CurrentService, DbSession
from app.routers.live import follow
from app.routers.scripture import last_place, save_found, to_read
from app.schemas import LineChange, ShengWord, SpeechStatus, TranscriptLine
from app.scripture.finder import ScriptureFinder
from app.speech.engine import Line, SpeechError, Utterance
from app.speech.language import Listen
from app.speech.listening import Measured
from app.speech.sheng import explain

router = APIRouter(prefix="/api", tags=["transcripts"])
logger = logging.getLogger(__name__)
SERVICE = "/churches/{church_id}/services/{service_id}"


def to_line(segment: TranscriptSegment, audio: AudioSession) -> TranscriptLine:
    return TranscriptLine(
        id=segment.id,
        spoken_at=audio.started_at + timedelta(milliseconds=segment.start_ms),
        language=segment.language,
        language_confidence=segment.language_confidence,
        text=segment.text,
        heard=segment.heard,
        sheng=[
            ShengWord(word=word, sw=meaning.sw, en=meaning.en)
            for word, meaning in explain(segment.text)
        ]
        if audio.language == "sheng"
        else [],
    )


def find_line(
    session: Session, service: Service, line_id: uuid.UUID
) -> tuple[TranscriptSegment, AudioSession]:
    """The line must belong to this service."""
    segment = session.get(TranscriptSegment, line_id)
    audio = session.get_one(AudioSession, segment.audio_session_id) if segment else None
    if segment is None or audio is None or audio.service_id != service.id:
        raise HTTPException(404, "This line was already deleted")
    return segment, audio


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
    """Removes a line for good."""
    segment, _ = find_line(session, service, line_id)
    # Passages that were approved or rejected stay in the records. Waiting ones go with the line.
    session.execute(
        delete(ScriptureDetection).where(
            ScriptureDetection.segment_id == segment.id, ScriptureDetection.status == "pending"
        )
    )
    session.delete(segment)
    session.commit()


@router.patch(f"{SERVICE}/transcript/{{line_id}}")
def correct_line(
    line_id: uuid.UUID, data: LineChange, service: CurrentService, session: DbSession
) -> TranscriptLine:
    """Saves the right words. The first ones are kept too, so that mistakes can be counted."""
    segment, audio = find_line(session, service, line_id)
    first = segment.heard or segment.text
    segment.text = " ".join(data.text.split())
    segment.heard = None if segment.text == first else first
    session.commit()
    return to_line(segment, audio)


class ServiceRun:
    """Saves what is heard in one service. Its methods run in the listening thread."""

    def __init__(self, state: Any, audio: AudioSession) -> None:
        self._state = state
        self._audio = audio
        self._finder = open_finder(state, audio.service_id)

    def save(self, utterance: Utterance, line: Line) -> dict[str, Any]:
        with Session(self._state.engine) as session:
            segment = TranscriptSegment(
                audio_session_id=self._audio.id,
                start_ms=utterance.ms_at(line.start),
                end_ms=utterance.ms_at(line.end),
                text=line.text,
                language=line.language,
                language_confidence=line.confidence,
            )
            session.add(segment)
            session.commit()
            return to_line(segment, self._audio).model_dump(mode="json")

    def change(self, line: dict[str, Any], text: str) -> dict[str, Any] | None:
        with Session(self._state.engine) as session:
            segment = session.get(TranscriptSegment, uuid.UUID(line["id"]))
            if segment is None or segment.text != line["text"]:
                return None
            segment.text = text
            session.commit()
            return to_line(segment, self._audio).model_dump(mode="json")

    def find_scripture(self, line: dict[str, Any]) -> list[dict[str, Any]]:
        if self._finder is None:
            return []
        with Session(self._state.engine) as session:
            saved = [
                save_found(
                    session,
                    self._audio.service_id,
                    uuid.UUID(line["id"]),
                    datetime.fromisoformat(line["spoken_at"]),
                    line["language"],
                    found,
                )
                for found in self._finder.find(line["text"], line["language"])
            ]
            session.commit()
            return [to_read(session, one).model_dump(mode="json") for one in saved if one]

    def end(self, measured: Measured) -> list[dict[str, Any]]:
        with Session(self._state.engine) as session:
            session.get_one(AudioSession, self._audio.id).ended_at = utc_now()
            session.commit()
            if measured.delays_ms:
                session.add(
                    ListeningMeasurement(
                        audio_session_id=self._audio.id,
                        app_version=APP_VERSION,
                        audio_seconds=measured.audio_seconds,
                        delays_ms=list(measured.delays_ms),
                        **asdict(measured.use),
                    )
                )
                session.commit()
        return []


@router.websocket(f"{SERVICE}/listen")
async def listen(
    websocket: WebSocket, church_id: uuid.UUID, service_id: uuid.UUID, language: Listen
) -> None:
    """Listens to a service, and saves the words."""
    state = websocket.app.state

    def begin() -> ServiceRun:
        with Session(state.engine, expire_on_commit=False) as session:
            service = session.get(Service, service_id)
            if service is None or service.church_id != church_id:
                raise SpeechError("Service not found")
            audio = AudioSession(
                service_id=service.id, language=language, model=state.speech.model_name(language)
            )
            session.add(audio)
            session.commit()
        return ServiceRun(state, audio)

    await follow(websocket, language, begin)


def open_finder(state: Any, service_id: uuid.UUID) -> ScriptureFinder | None:
    """Without it the transcript still works, so a problem here must not stop listening."""
    try:
        library = state.library.open()
        with Session(state.engine) as session:
            return ScriptureFinder(library, last_place(session, service_id))
    except Exception:
        logger.exception("Scripture cannot be detected")
        return None
