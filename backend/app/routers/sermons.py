"""Sermon records: what a church keeps about each sermon, finding it again, and saving it."""

import re
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session

from app.models import SermonRecord, Service
from app.routers.churches import CurrentChurch, CurrentService, DbSession
from app.routers.scripture import SERVICE
from app.schemas import (
    KeyPoint,
    MatchRead,
    PassageRead,
    RecordChange,
    RecordRead,
    RecordSuggestions,
    SermonRead,
    ServiceRead,
    VerseRead,
)
from app.scripture.quotes import split_words
from app.sermons.document import build_document
from app.sermons.highlights import choose_highlights
from app.sermons.pdf import write_pdf
from app.sermons.record import is_word_for_word, transcript, used_passages
from app.sermons.search import SHOWN, find_sermons
from app.sermons.topics import suggest_topics
from app.sermons.word import write_word

router = APIRouter(prefix="/api", tags=["sermons"])
WRITERS = {
    "docx": (
        write_word,
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ),
    "pdf": (write_pdf, "application/pdf"),
}


def record_of(session: Session, service: Service) -> SermonRecord:
    """The saved record, or an empty one that is not saved yet."""
    return session.get(SermonRecord, service.id) or SermonRecord(
        service_id=service.id, title="", preacher="", summary="", topics=[], key_points=[]
    )


def to_read(session: Session, record: SermonRecord) -> RecordRead:
    lines = transcript(session, record.service_id)
    return RecordRead(
        title=record.title,
        preacher=record.preacher,
        summary=record.summary,
        topics=record.topics,
        key_points=[
            KeyPoint(text=point, word_for_word=is_word_for_word(point, lines))
            for point in record.key_points
        ],
        passages=[
            PassageRead(
                label=used.label,
                language=used.bible.language,
                translation=used.bible.code,
                verses=[
                    VerseRead(number=verse.verse, text=verse.text) for verse in used.verses(session)
                ],
                projected=used.projected,
            )
            for used in used_passages(session, record.service_id)
        ],
        lines=len(lines),
    )


@router.get(f"{SERVICE}/record")
def read_record(service: CurrentService, session: DbSession) -> RecordRead:
    return to_read(session, record_of(session, service))


@router.put(f"{SERVICE}/record")
def save_record(data: RecordChange, service: CurrentService, session: DbSession) -> RecordRead:
    record = record_of(session, service)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(record, key, value)
    session.add(record)
    session.commit()
    return to_read(session, record)


@router.get(f"{SERVICE}/record/suggestions")
def suggest(request: Request, service: CurrentService, session: DbSession) -> RecordSuggestions:
    """Ideas from the transcript. Nothing is saved until the operator keeps it."""
    lines = [(line.text, line.language) for line in transcript(session, service.id)]
    if not lines:
        return RecordSuggestions(lines=0, topics=[], key_points=[])
    quotes = request.app.state.library.open().quotes
    return RecordSuggestions(
        lines=len(lines),
        topics=suggest_topics(lines),
        key_points=choose_highlights(
            lines, lambda text, language: quotes[language].find(split_words(text)) is not None
        ),
    )


@router.get(f"{SERVICE}/record/file.{{kind}}")
def save_as_file(
    kind: Literal["docx", "pdf"],
    church: CurrentChurch,
    service: CurrentService,
    session: DbSession,
    transcript: bool = True,
) -> Response:
    document = build_document(session, church, service, record_of(session, service), transcript)
    write, media_type = WRITERS[kind]
    day = service.starts_at.astimezone().date().isoformat()
    # Windows does not allow some of these characters in a file name.
    title = re.sub(r'[\x00-\x1f<>:"/\\|?*]+', " ", document.title)
    name = " ".join(f"{day} {title}".split())[:120].rstrip(". ")
    return Response(
        write(document),
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}.{kind}"},
    )


@router.get("/churches/{church_id}/sermons")
def list_sermons(
    request: Request,
    church: CurrentChurch,
    session: DbSession,
    words: Annotated[str, Query(max_length=80)] = "",
) -> list[SermonRead]:
    """This church's sermons, newest first. With words, only the ones that have them."""
    if words.strip() and not re.search(r"[^\W_]", words):
        raise HTTPException(422, "Type a word, a name or a passage.")
    chapters = request.app.state.library.chapters() if words.strip() else {}
    return [
        SermonRead(
            service=ServiceRead.model_validate(sermon.service),
            title=sermon.record.title if sermon.record else "",
            preacher=sermon.record.preacher if sermon.record else "",
            topics=sermon.record.topics if sermon.record else [],
            lines=sermon.lines,
            matches=[MatchRead.model_validate(match) for match in sermon.matches[:SHOWN]],
            more=max(0, len(sermon.matches) - SHOWN),
        )
        for sermon in find_sermons(session, church.id, words, chapters)
    ]
