"""Finds sermons by the words that were spoken or written about them, or by a passage."""

import re
import unicodedata
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AudioSession,
    BibleTranslation,
    ProjectedSlide,
    ScriptureDetection,
    SermonRecord,
    Service,
    TranscriptSegment,
)
from app.scripture.books import MEANINGS, spell
from app.scripture.parser import Reference, find_references

SHOWN = 3  # matches for each sermon
AROUND = 90  # letters kept on each side of a match in a long text


@dataclass(frozen=True)
class Match:
    where: str  # "Transcript", "Scripture", "Summary" and so on
    text: str
    spoken_at: datetime | None = None


@dataclass
class Sermon:
    service: Service
    record: SermonRecord | None
    lines: int
    matches: list[Match] = field(default_factory=list)


def simple(text: str) -> str:
    """Small letters without accents, so that "ngugi" finds "Ngũgĩ". Keeps the same length."""
    if text.isascii():
        return text.lower()
    return "".join(unicodedata.normalize("NFD", letter)[0] for letter in text).lower()


class Words:
    """What was typed. A text matches when it has every word, or words that begin with them."""

    def __init__(self, typed: str) -> None:
        self.each = re.findall(r"[^\W_]+", simple(typed))
        self._patterns = [re.compile(rf"(?<![^\W_]){word}") for word in self.each]

    def match(self, text: str) -> re.Match[str] | None:
        found = [pattern.search(simple(text)) for pattern in self._patterns]
        return found[0] if found and all(found) else None


def excerpt(text: str, position: int) -> str:
    start, end = max(0, position - AROUND), position + AROUND
    if start:
        start = text.find(" ", start, position) + 1 or start
    if end < len(text):
        end = max(text.rfind(" ", position, end), position + 1)
    middle = " ".join(text[start:end].split())
    return f"{'…' if start else ''}{middle}{'…' if end < len(text) else ''}"


def wanted_passages(
    typed: str, chapters: dict[tuple[int, int], int]
) -> tuple[tuple[int, ...], Reference | None]:
    """The books that were typed, and the exact passage if there was one."""
    if books := MEANINGS.get(tuple(spell(typed).split())):
        return books, None
    mentions, _ = find_references(f"book {typed}", chapters)
    if len(mentions) == 1 and not mentions[0].note:
        return (mentions[0].reference.book,), mentions[0].reference
    return (), None


def overlap(wanted: Reference, first: int | None, last: int | None) -> bool:
    if wanted.first is None or first is None:
        return True  # one of them is the whole chapter
    return first <= (wanted.last or wanted.first) and wanted.first <= (last or first)


def find_sermons(
    session: Session, church_id: uuid.UUID, typed: str, chapters: dict[tuple[int, int], int]
) -> list[Sermon]:
    """The church's services, newest first. With words, only those that have them."""
    services = session.scalars(
        select(Service).where(Service.church_id == church_id).order_by(Service.starts_at.desc())
    ).all()
    mine = select(Service.id).where(Service.church_id == church_id)
    records = {
        record.service_id: record
        for record in session.scalars(select(SermonRecord).where(SermonRecord.service_id.in_(mine)))
    }
    counted = (
        select(AudioSession.service_id, func.count())
        .join(TranscriptSegment, TranscriptSegment.audio_session_id == AudioSession.id)
        .where(AudioSession.service_id.in_(mine))
        .group_by(AudioSession.service_id)
    )
    lines = {service_id: count for service_id, count in session.execute(counted)}
    sermons = [
        Sermon(service, records.get(service.id), lines.get(service.id, 0)) for service in services
    ]
    if not typed.strip():
        return sermons

    words = Words(typed)
    spoken = spoken_matches(session, mine, words)
    passages = passage_matches(session, mine, *wanted_passages(typed, chapters))
    for sermon in sermons:
        service_id = sermon.service.id
        written = written_matches(sermon, words)
        heard = spoken[service_id]
        # A key point is often a transcript line, which is already in the results.
        written = [m for m in written if not any(m.text in other.text for other in heard)]
        sermon.matches = [*passages[service_id], *written, *heard]
    return [sermon for sermon in sermons if sermon.matches]


def written_matches(sermon: Sermon, words: Words) -> list[Match]:
    texts = [("Service", sermon.service.name)]
    if record := sermon.record:
        texts += [("Title", record.title), ("Preacher", record.preacher)]
        texts += [("Topic", topic) for topic in record.topics]
        texts += [("Summary", record.summary)]
        texts += [("Key point", point) for point in record.key_points]
    return [
        Match(where, excerpt(text, found.start()))
        for where, text in texts
        if (found := words.match(text))
    ]


def spoken_matches(session: Session, mine, words: Words) -> dict[uuid.UUID, list[Match]]:
    found: dict[uuid.UUID, list[Match]] = defaultdict(list)
    if not words.each:
        return found
    query = (
        select(
            AudioSession.service_id,
            AudioSession.started_at,
            TranscriptSegment.start_ms,
            TranscriptSegment.text,
        )
        .join(AudioSession, TranscriptSegment.audio_session_id == AudioSession.id)
        .where(AudioSession.service_id.in_(mine))
        .order_by(AudioSession.started_at, TranscriptSegment.start_ms)
    )
    for service_id, started_at, start_ms, text in session.execute(query):
        if match := words.match(text):
            when = started_at + timedelta(milliseconds=start_ms)
            found[service_id].append(Match("Transcript", excerpt(text, match.start()), when))
    return found


def passage_matches(
    session: Session, mine, books: tuple[int, ...], wanted: Reference | None
) -> dict[uuid.UUID, list[Match]]:
    """Passages that were approved, or that the congregation saw."""
    labels: dict[uuid.UUID, dict[str, Match]] = defaultdict(dict)
    if not books:
        return defaultdict(list)
    bibles = session.execute(select(BibleTranslation.code, BibleTranslation.language))
    languages = {code: language for code, language in bibles}
    for table, when in (
        (ScriptureDetection, ScriptureDetection.spoken_at),
        (ProjectedSlide, ProjectedSlide.shown_at),
    ):
        query = select(table).where(table.service_id.in_(mine), table.book.in_(books))
        if table is ScriptureDetection:
            query = query.where(ScriptureDetection.status == "approved")
        if wanted:
            query = query.where(table.chapter == wanted.chapter)
        for row in session.scalars(query.order_by(when)):
            if wanted and not overlap(wanted, row.first_verse, row.last_verse):
                continue
            reference = Reference(row.book, row.chapter, row.first_verse, row.last_verse)
            at = row.spoken_at if table is ScriptureDetection else row.shown_at
            label = reference.label(languages[row.translation])
            labels[row.service_id].setdefault(label, Match("Scripture", label, at))
    return defaultdict(
        list, {service_id: list(found.values()) for service_id, found in labels.items()}
    )
