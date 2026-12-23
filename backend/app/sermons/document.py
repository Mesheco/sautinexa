"""The sermon document: what it says and in which order. word.py and pdf.py give it a look."""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from sqlalchemy.orm import Session

from app.models import Church, SermonRecord, Service
from app.sermons.record import is_word_for_word, transcript, used_passages

Kind = Literal["title", "details", "heading", "passage", "note", "text", "point", "verse", "line"]
WRITTEN_BY_COMPUTER = (
    "Written down by speech recognition, and not checked by a person. It can contain mistakes."
)


@dataclass(frozen=True)
class Block:
    kind: Kind
    text: str
    lead: str = ""  # comes first, in small letters: a verse number or a time
    language: str = "en"


@dataclass(frozen=True)
class SermonDocument:
    title: str
    author: str
    church: str
    blocks: tuple[Block, ...]


def clean(text: str) -> str:
    """Leaves out invisible control characters, which Word files may not contain."""
    return re.sub(r"[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]", "", text)


def written_date(moment: datetime) -> str:
    """In the time zone of this computer, such as "Sunday 27 December 2026, 09:00"."""
    here = moment.astimezone()
    return f"{here:%A} {here.day} {here:%B %Y, %H:%M}"


def build_document(
    session: Session,
    church: Church,
    service: Service,
    record: SermonRecord,
    with_transcript: bool,
) -> SermonDocument:
    title = record.title or service.name
    blocks = [
        Block(block.kind, clean(block.text), block.lead, block.language)
        for block in write(session, church, service, record, title, with_transcript)
    ]
    return SermonDocument(
        clean(title), clean(record.preacher or church.name), clean(church.name), tuple(blocks)
    )


def write(
    session: Session,
    church: Church,
    service: Service,
    record: SermonRecord,
    title: str,
    with_transcript: bool,
) -> Iterator[Block]:
    lines = transcript(session, service.id)
    passages = used_passages(session, service.id)

    yield Block("title", title)
    if record.preacher:
        yield Block("details", record.preacher)
    place = f"{church.name}, {church.location}" if church.location else church.name
    yield Block("details", place)
    named = "" if title == service.name else f"{service.name}, "
    yield Block("details", named + written_date(service.starts_at))
    if record.topics:
        yield Block("details", f"Topics: {', '.join(record.topics)}")

    if record.summary:
        yield Block("heading", "Summary")
        for paragraph in record.summary.splitlines():
            if paragraph.strip():
                yield Block("text", paragraph.strip())

    if record.key_points:
        yield Block("heading", "Key points")
        quoted = [is_word_for_word(point, lines) for point in record.key_points]
        if any(quoted):
            yield Block(
                "note",
                "Points in quotation marks are sentences from the transcript, as speech "
                "recognition wrote them down.",
            )
        for point, word_for_word in zip(record.key_points, quoted, strict=True):
            yield Block("point", f"“{point}”" if word_for_word else point)

    if passages:
        yield Block("heading", "Scripture")
        for used in passages:
            yield Block("passage", f"{used.label} ({used.bible.name})")
            for verse in used.verses(session):
                yield Block("verse", verse.text, str(verse.verse), used.bible.language)
        bibles = {used.bible.code: used.bible for used in passages}
        for bible in bibles.values():
            yield Block("note", f"{bible.name}: {bible.licence}")

    if with_transcript and lines:
        yield Block("heading", "Transcript")
        yield Block("note", WRITTEN_BY_COMPUTER)
        for line in lines:
            yield Block("line", line.text, f"{line.spoken_at.astimezone():%H:%M}", line.language)
