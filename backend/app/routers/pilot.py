"""Reading a known text aloud to test SautiNexa, and the results of a real service."""

import statistics
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, WebSocket
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import APP_VERSION
from app.models import Church, ServiceCheck, VoiceTest, utc_now
from app.pilot.readings import READINGS, Reading
from app.pilot.results import service_rows
from app.pilot.score import compare, count_passages, mistakes, words_of
from app.routers.churches import CurrentChurch, CurrentService, DbSession
from app.routers.live import follow
from app.schemas import (
    ReadingRead,
    ServiceCheckChange,
    ServiceResults,
    TranscriptLine,
    VoiceTestRead,
    VoiceTests,
)
from app.scripture.finder import ScriptureFinder
from app.speech.engine import Line, SpeechError, Utterance
from app.speech.language import Listen
from app.speech.listening import Measured

router = APIRouter(prefix="/api", tags=["pilot"])
SERVICE = "/churches/{church_id}/services/{service_id}"
TESTS = "/churches/{church_id}/voice-tests"
SHOWN = 20


class TestRun:
    """Compares what is heard with the text. The words themselves are not saved."""

    def __init__(self, state: Any, church_id: uuid.UUID, reading: Reading, **details: str) -> None:
        self._state = state
        self._church_id = church_id
        self._reading = reading
        self._details = details
        self._text: list[str] = []
        self._found: list[Any] = []
        self._finder = ScriptureFinder(state.library.open()) if reading.passages else None

    def save(self, utterance: Utterance, line: Line) -> dict[str, Any]:
        self._text.append(line.text)
        return TranscriptLine(
            id=uuid.uuid4(),
            spoken_at=utc_now(),
            language=line.language,
            language_confidence=line.confidence,
            text=line.text,
            heard=None,
        ).model_dump(mode="json")

    def change(self, line: dict[str, Any], text: str) -> dict[str, Any]:
        self._text[-1] = text
        return {**line, "text": text}

    def find_scripture(self, line: dict[str, Any]) -> list[dict[str, Any]]:
        if self._finder:
            self._found += [
                one.reference for one in self._finder.find(line["text"], line["language"])
            ]
        return []

    def end(self, measured: Measured) -> list[dict[str, Any]]:
        heard = words_of(" ".join(self._text))
        if not heard:
            return []
        said = words_of(self._reading.text)
        steps = compare(said, heard)
        same = sum(step.kind == "same" for step in steps)
        missed, wrong = [], []
        if self._reading.passages:
            found, wrong = count_passages(self._reading.passages, self._found)
            missed = [one for one in self._reading.passages if one not in found]
            total, bad = len(self._reading.passages), len(missed)
        else:
            total, bad = len(said), mistakes(steps)
        test = VoiceTest(
            church_id=self._church_id,
            app_version=APP_VERSION,
            reading=self._reading.code,
            total=total,
            mistakes=bad,
            wrong_passages=len(wrong),
            typical_delay_ms=round(statistics.median(measured.delays_ms)),
            **self._details,
        )
        # Somebody who stopped early, or read something else, would get a meaningless number.
        complete = same >= len(said) / 3 and len(heard) >= len(said) / 2
        with Session(self._state.engine, expire_on_commit=False) as session:
            if complete:
                session.add(test)
                session.commit()
        return [
            {
                "type": "result",
                "test": VoiceTestRead.model_validate(test).model_dump(mode="json")
                if complete
                else None,
                "steps": [
                    {"kind": step.kind, "said": step.said, "heard": step.heard} for step in steps
                ],
                "written": " ".join(self._text),
                "missed": [one.label() for one in missed],
                "wrong": [one.label() for one in wrong],
            }
        ]


@router.get(TESTS)
def read_tests(church: CurrentChurch, session: DbSession) -> VoiceTests:
    results = session.scalars(
        select(VoiceTest)
        .where(VoiceTest.church_id == church.id)
        .order_by(VoiceTest.made_at.desc())
        .limit(SHOWN)
    )
    return VoiceTests(
        readings=[ReadingRead.model_validate(one) for one in READINGS.values()],
        results=[VoiceTestRead.model_validate(one) for one in results],
    )


@router.delete(f"{TESTS}/{{test_id}}", status_code=204)
def delete_test(test_id: uuid.UUID, church: CurrentChurch, session: DbSession) -> None:
    test = session.get(VoiceTest, test_id)
    if test is None or test.church_id != church.id:
        raise HTTPException(404, "This test was already deleted")
    session.delete(test)
    session.commit()


@router.websocket(f"{TESTS}/listen")
async def listen(
    websocket: WebSocket,
    church_id: uuid.UUID,
    reading: str,
    language: Listen,
    microphone: Annotated[str, Query(max_length=200)] = "",
) -> None:
    """Listens to somebody who reads one of the texts."""
    state = websocket.app.state

    def begin() -> TestRun:
        with Session(state.engine) as session:
            if session.get(Church, church_id) is None or reading not in READINGS:
                raise SpeechError("This test does not exist.")
        return TestRun(
            state,
            church_id,
            READINGS[reading],
            language=language,
            model=state.speech.model_name(language),
            microphone=microphone,
        )

    await follow(websocket, language, begin)


def results_of(session: Session, service_id: uuid.UUID, check: ServiceCheck) -> ServiceResults:
    return ServiceResults(
        missed=check.missed,
        wrong_on_screen=check.wrong_on_screen,
        rows=service_rows(session, service_id, check),
    )


@router.get(f"{SERVICE}/results")
def read_results(service: CurrentService, session: DbSession) -> ServiceResults:
    check = session.get(ServiceCheck, service.id) or ServiceCheck(service_id=service.id)
    return results_of(session, service.id, check)


@router.put(f"{SERVICE}/results")
def save_counts(
    data: ServiceCheckChange, service: CurrentService, session: DbSession
) -> ServiceResults:
    check = session.get(ServiceCheck, service.id) or ServiceCheck(service_id=service.id)
    check.missed, check.wrong_on_screen = data.missed, data.wrong_on_screen
    session.add(check)
    session.commit()
    return results_of(session, service.id, check)
