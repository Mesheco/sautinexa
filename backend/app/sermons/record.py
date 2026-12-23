"""Gathers what is known about one sermon, for the dashboard and for saving as a file."""

import uuid
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AudioSession,
    BibleTranslation,
    BibleVerse,
    ProjectedSlide,
    ScriptureDetection,
    TranscriptSegment,
)
from app.scripture.bible import passage
from app.scripture.parser import Reference


@dataclass(frozen=True)
class SpokenLine:
    spoken_at: datetime
    language: str
    text: str


@dataclass(frozen=True)
class UsedPassage:
    reference: Reference
    bible: BibleTranslation
    at: datetime
    projected: bool

    @property
    def label(self) -> str:
        return self.reference.label(self.bible.language)

    def verses(self, session: Session) -> list[BibleVerse]:
        return passage(session, self.bible.code, self.reference)


def transcript(session: Session, service_id: uuid.UUID) -> list[SpokenLine]:
    query = (
        select(AudioSession.started_at, TranscriptSegment)
        .join(AudioSession, TranscriptSegment.audio_session_id == AudioSession.id)
        .where(AudioSession.service_id == service_id)
        .order_by(AudioSession.started_at, TranscriptSegment.start_ms)
    )
    return [
        SpokenLine(
            started_at + timedelta(milliseconds=segment.start_ms), segment.language, segment.text
        )
        for started_at, segment in session.execute(query)
    ]


def same_words(text: str) -> str:
    return " ".join(text.split())


def is_word_for_word(point: str, lines: list[SpokenLine]) -> bool:
    return any(same_words(point) in same_words(line.text) for line in lines)


def inside(small: Reference, large: Reference) -> bool:
    if (small.book, small.chapter) != (large.book, large.chapter):
        return False
    if large.first is None:
        return True
    if small.first is None:
        return False
    return large.first <= small.first and (small.last or small.first) <= (large.last or large.first)


def follows(before: Reference, after: Reference) -> bool:
    """True when the second passage begins with the verse after the first."""
    return (
        (before.book, before.chapter) == (after.book, after.chapter)
        and before.first is not None
        and after.first == (before.last or before.first) + 1
    )


def used_passages(session: Session, service_id: uuid.UUID) -> list[UsedPassage]:
    """What was approved, and any verses beside it that were projected too, in order."""
    bibles = {bible.code: bible for bible in session.scalars(select(BibleTranslation))}
    slides = session.scalars(
        select(ProjectedSlide)
        .where(ProjectedSlide.service_id == service_id)
        .order_by(ProjectedSlide.shown_at)
    ).all()
    approved = session.scalars(
        select(ScriptureDetection)
        .where(ScriptureDetection.service_id == service_id, ScriptureDetection.status == "approved")
        .order_by(ScriptureDetection.spoken_at, ScriptureDetection.created_at)
    )

    used: list[UsedPassage] = []
    for one in approved:
        reference = Reference(one.book, one.chapter, one.first_verse, one.last_verse)
        if any(p.reference == reference and p.bible.code == one.translation for p in used):
            continue
        projected = any(
            slide.translation == one.translation
            and inside(
                reference,
                Reference(slide.book, slide.chapter, slide.first_verse, slide.last_verse),
            )
            or slide.detection_id == one.id
            for slide in slides
        )
        used.append(UsedPassage(reference, bibles[one.translation], one.spoken_at, projected))

    beside: list[UsedPassage] = []
    for slide in slides:
        reference = Reference(slide.book, slide.chapter, slide.first_verse, slide.last_verse)
        if any(
            p.bible.code == slide.translation and inside(reference, p.reference)
            for p in (*used, *beside)
        ):
            continue
        latest = beside[-1] if beside else None
        # Pressing Next through a chapter is one passage, not one for each verse.
        if latest and latest.bible.code == slide.translation:
            if follows(latest.reference, reference):
                grown = replace(latest.reference, last=reference.last or reference.first)
                beside[-1] = replace(latest, reference=grown)
                continue
        beside.append(UsedPassage(reference, bibles[slide.translation], slide.shown_at, True))
    return sorted([*used, *beside], key=lambda one: one.at)
