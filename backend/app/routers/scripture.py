"""Bibles, and the scripture that was detected in each service."""

import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.access.rules import CurrentVisitor
from app.models import (
    BibleTranslation,
    Church,
    ScriptureDetection,
    Service,
    utc_now,
)
from app.routers.churches import CurrentChurch, CurrentService, DbSession
from app.schemas import (
    BibleChoice,
    BibleRead,
    ChurchRead,
    DetectionCreate,
    DetectionRead,
    DetectionUpdate,
    SearchResult,
    VerseRead,
)
from app.scripture.bible import bible_for, passage, search
from app.scripture.finder import Found
from app.scripture.parser import Place, Reference, find_references
from app.speech.language import evidence

router = APIRouter(prefix="/api", tags=["scripture"])
SERVICE = "/churches/{church_id}/services/{service_id}"


def reference_of(detection: ScriptureDetection) -> Reference:
    return Reference(detection.book, detection.chapter, detection.first_verse, detection.last_verse)


def put_reference(detection: ScriptureDetection, reference: Reference) -> None:
    detection.book = reference.book
    detection.chapter = reference.chapter
    detection.first_verse = reference.first
    detection.last_verse = reference.last


def to_read(session: Session, detection: ScriptureDetection) -> DetectionRead:
    reference = reference_of(detection)
    verses = passage(session, detection.translation, reference)
    language = session.get_one(BibleTranslation, detection.translation).language
    return DetectionRead(
        id=detection.id,
        spoken_at=detection.spoken_at,
        found_by=detection.found_by,
        heard=detection.heard,
        language=detection.language,
        label=reference.label(language),
        certain=detection.certain,
        note=detection.note,
        alternatives=detection.alternatives,
        translation=detection.translation,
        verses=[VerseRead(number=verse.verse, text=verse.text) for verse in verses],
        status=detection.status,
    )


def save_found(
    session: Session,
    service_id: uuid.UUID,
    segment_id: uuid.UUID,
    spoken_at: datetime,
    language: str,
    found: Found,
) -> ScriptureDetection | None:
    """Saves scripture that was heard. Returns None when no Bible is installed."""
    church = session.get_one(Church, session.get_one(Service, service_id).church_id)
    translation = bible_for(session, church, language)
    if translation is None:
        return None
    if found.found_by == "quotation" and (earlier := continued(session, service_id, found)):
        earlier.last_verse = found.reference.first
        earlier.heard = f"{earlier.heard} {found.heard}"
        earlier.certain = earlier.certain and found.certain
        session.flush()
        return earlier
    detection = ScriptureDetection(
        service_id=service_id,
        segment_id=segment_id,
        spoken_at=spoken_at,
        found_by=found.found_by,
        heard=found.heard,
        language=language,
        certain=found.certain,
        note=found.note,
        alternatives=[other.label(language) for other in found.alternatives],
        first_understood=found.reference.label(),
        translation=translation,
        status="pending",
    )
    put_reference(detection, found.reference)
    session.add(detection)
    session.flush()
    return detection


def continued(session: Session, service_id: uuid.UUID, found: Found) -> ScriptureDetection | None:
    """The waiting card that this verse carries on from, when a passage is read aloud."""
    latest = session.scalar(
        select(ScriptureDetection)
        .where(ScriptureDetection.service_id == service_id)
        .order_by(ScriptureDetection.created_at.desc())
        .limit(1)
    )
    if latest is None or latest.found_by != "quotation" or latest.status != "pending":
        return None
    before = latest.last_verse or latest.first_verse or 0
    here = (latest.book, latest.chapter, before + 1)
    verse = found.reference
    return latest if here == (verse.book, verse.chapter, verse.first) else None


def last_place(session: Session, service_id: uuid.UUID) -> Place | None:
    """Where the sermon was, when listening starts again in the same service."""
    latest = session.scalar(
        select(ScriptureDetection)
        .where(ScriptureDetection.service_id == service_id, ScriptureDetection.status != "rejected")
        .order_by(ScriptureDetection.created_at.desc())
        .limit(1)
    )
    return Place(latest.book, latest.chapter) if latest else None


def understand(request: Request, typed: str) -> Reference:
    """Reads a passage that the operator typed. It must be exact, so nothing is guessed."""
    chapters = request.app.state.library.chapters()
    if not chapters:
        raise HTTPException(409, "No Bible is installed. Close SautiNexa and start it again.")
    # "Book" tells the parser that a name such as Mark or Kutoka is a book here.
    mentions, _ = find_references(f"book {typed}", chapters)
    if len(mentions) != 1:
        raise HTTPException(
            422, "That passage was not found. Type it like John 3:16 or Warumi 8:28-30."
        )
    if mentions[0].note:
        raise HTTPException(422, mentions[0].note)
    return mentions[0].reference


def get_detection(
    detection_id: uuid.UUID, service: CurrentService, session: DbSession
) -> ScriptureDetection:
    detection = session.get(ScriptureDetection, detection_id)
    if detection is None or detection.service_id != service.id:
        raise HTTPException(404, "This passage is no longer in the list")
    return detection


@router.get("/bibles", response_model=list[BibleRead])
def list_bibles(session: DbSession) -> Any:
    return session.scalars(select(BibleTranslation).order_by(BibleTranslation.sort_order)).all()


@router.patch("/churches/{church_id}/bibles", response_model=ChurchRead)
def choose_bibles(data: BibleChoice, church: CurrentChurch, session: DbSession) -> Any:
    """Changes which Bible is shown, also for the passages that are still waiting."""
    services = select(Service.id).where(Service.church_id == church.id)
    for language, field in (("en", "english_bible"), ("sw", "kiswahili_bible")):
        code = getattr(data, field)
        if code is None:
            continue
        bible = session.get(BibleTranslation, code)
        if bible is None or bible.language != language:
            raise HTTPException(422, "That Bible is not installed for this language")
        setattr(church, field, code)
        session.execute(
            update(ScriptureDetection)
            .where(
                ScriptureDetection.service_id.in_(services),
                ScriptureDetection.status == "pending",
                ScriptureDetection.language == language,
            )
            .values(translation=code)
        )
    session.commit()
    return church


@router.get("/churches/{church_id}/search")
def search_bibles(
    words: Annotated[str, Query(min_length=1, max_length=80)],
    church: CurrentChurch,
    session: DbSession,
) -> list[SearchResult]:
    """Finds verses with all of these words, in the Bibles that this church uses."""
    results = []
    for language in ("en", "sw"):
        translation = bible_for(session, church, language)
        if translation is None:
            continue
        for verse in search(session, translation, words):
            label = Reference(verse.book, verse.chapter, verse.verse).label(language)
            results.append(
                SearchResult(
                    label=label, language=language, translation=translation, text=verse.text
                )
            )
    return results


@router.get(f"{SERVICE}/scripture")
def list_detections(
    service: CurrentService, visitor: CurrentVisitor, session: DbSession
) -> list[DetectionRead]:
    query = (
        select(ScriptureDetection)
        .where(ScriptureDetection.service_id == service.id)
        .order_by(ScriptureDetection.created_at)
    )
    if visitor.may("approver", service.church_id):
        return [to_read(session, detection) for detection in session.scalars(query)]
    # A phone that only changes slides does not get the preacher's words.
    approved = session.scalars(query.where(ScriptureDetection.status == "approved"))
    return [to_read(session, one).model_copy(update={"heard": "", "note": ""}) for one in approved]


@router.post(f"{SERVICE}/scripture", status_code=201)
def add_detection(
    data: DetectionCreate,
    request: Request,
    church: CurrentChurch,
    service: CurrentService,
    session: DbSession,
) -> DetectionRead:
    """Adds a passage that the operator typed. It waits for approval like any other."""
    reference = understand(request, data.passage)
    language = data.language
    if language is None:
        language = "sw" if sum(evidence(word) for word in data.passage.split()) > 0 else "en"
    translation = bible_for(session, church, language) or bible_for(session, church, "en")
    detection = ScriptureDetection(
        service_id=service.id,
        spoken_at=utc_now(),
        found_by="operator",
        heard=data.passage,
        language=language,
        certain=True,
        note="",
        alternatives=[],
        first_understood=reference.label(),
        translation=translation,
        status="pending",
    )
    put_reference(detection, reference)
    session.add(detection)
    session.commit()
    return to_read(session, detection)


@router.patch(f"{SERVICE}/scripture/{{detection_id}}")
def update_detection(
    data: DetectionUpdate,
    request: Request,
    church: CurrentChurch,
    detection: Annotated[ScriptureDetection, Depends(get_detection)],
    session: DbSession,
) -> DetectionRead:
    if data.passage is not None:
        if detection.status != "pending":
            raise HTTPException(409, "Undo the decision before you change this passage")
        put_reference(detection, understand(request, data.passage))
        detection.certain, detection.note, detection.alternatives = True, "", []
    if data.status is not None:
        if request.app.state.stages.of(church.id).is_showing(detection.id):
            raise HTTPException(409, "This passage is on the projector. Clear the screen first.")
        shown = to_read(session, detection)
        if data.status == "approved":
            if data.seen != f"{shown.label} {shown.translation}":
                raise HTTPException(409, "This passage has just changed. Read it again first.")
            if not shown.verses:
                raise HTTPException(409, f"The {shown.translation} does not have this verse")
        detection.status = data.status
        detection.decided_at = None if data.status == "pending" else utc_now()
    session.commit()
    return to_read(session, detection)
