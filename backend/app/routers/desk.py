"""The Pastor's Desk: sermons that a pastor prepares alone, before the service."""

import re
import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.access.rules import CurrentVisitor
from app.models import BibleTranslation, Church, ScriptureDetection, SermonDraft, utc_now
from app.routers.churches import CurrentChurch, DbSession, get_service
from app.routers.scripture import put_reference, understand
from app.schemas import (
    SendPassages,
    SentPassages,
    SermonDraftChange,
    SermonDraftLine,
    SermonDraftRead,
    StudyPassage,
    StudyText,
    VerseRead,
)
from app.scripture.bible import bible_for, passage
from app.scripture.parser import Reference
from app.sermons.document import Block, SermonDocument, clean
from app.sermons.word import write_word

router = APIRouter(prefix="/api/churches/{church_id}", tags=["desk"])
MOST_SERMONS = 500
PLANNED = "Planned by the pastor"
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def writer(visitor: CurrentVisitor) -> uuid.UUID:
    """Whose desk this is. Without accounts nobody has one, because nothing could be private."""
    if visitor.user_id is None:
        raise HTTPException(409, "Turn sign-in on first, so that your sermons stay private.")
    return visitor.user_id


Writer = Annotated[uuid.UUID, Depends(writer)]


def get_sermon(
    sermon_id: uuid.UUID, user_id: Writer, church: CurrentChurch, session: DbSession
) -> SermonDraft:
    """Only the writer finds a sermon. The owner and administrators do not even learn of it."""
    sermon = session.get(SermonDraft, sermon_id)
    if sermon is None or sermon.user_id != user_id or sermon.church_id != church.id:
        raise HTTPException(404, "This sermon is not on your desk.")
    return sermon


CurrentSermon = Annotated[SermonDraft, Depends(get_sermon)]


@router.get("/desk", response_model=list[SermonDraftLine])
def list_sermons(user_id: Writer, church: CurrentChurch, session: DbSession):
    query = select(SermonDraft).where(
        SermonDraft.user_id == user_id, SermonDraft.church_id == church.id
    )
    return session.scalars(query.order_by(SermonDraft.created_at.desc())).all()


@router.post("/desk", status_code=201, response_model=SermonDraftRead)
def start_sermon(user_id: Writer, church: CurrentChurch, session: DbSession):
    if len(list_sermons(user_id, church, session)) >= MOST_SERMONS:
        raise HTTPException(409, "Your desk is full. Delete an old sermon first.")
    sermon = SermonDraft(user_id=user_id, church_id=church.id)
    session.add(sermon)
    session.commit()
    return sermon


@router.get("/desk/{sermon_id}", response_model=SermonDraftRead)
def read_sermon(sermon: CurrentSermon):
    return sermon


@router.patch("/desk/{sermon_id}", response_model=SermonDraftRead)
def change_sermon(
    data: SermonDraftChange, sermon: CurrentSermon, request: Request, session: DbSession
):
    changes = data.model_dump(exclude_unset=True, exclude={"saves"})
    if "passages" in changes:
        read = [understand(request, typed).label() for typed in changes["passages"]]
        changes["passages"] = list(dict.fromkeys(read))
    # In one step, so that a second window cannot slip in between the check and the change.
    changed = session.execute(
        update(SermonDraft)
        .where(SermonDraft.id == sermon.id, SermonDraft.saves == data.saves)
        .values(**changes, saves=data.saves + 1, updated_at=utc_now())
    )
    if changed.rowcount == 0:
        raise HTTPException(
            412, "This sermon was changed in another window. Copy your new words, then reload."
        )
    session.commit()
    session.refresh(sermon)
    return sermon


@router.delete("/desk/{sermon_id}", status_code=204)
def delete_sermon(sermon: CurrentSermon, session: DbSession) -> None:
    session.delete(sermon)
    session.commit()


def study_text(session: Session, code: str, reference: Reference) -> StudyText:
    bible = session.get_one(BibleTranslation, code)
    return StudyText(
        label=reference.label(bible.language),
        translation=code,
        name=bible.name,
        language=bible.language,
        verses=[
            VerseRead(number=verse.verse, text=verse.text)
            for verse in passage(session, code, reference)
        ],
    )


def church_bibles(session: Session, church: Church) -> list[str]:
    return [code for code in (bible_for(session, church, one) for one in ("sw", "en")) if code]


@router.get("/study")
def study(
    typed: Annotated[str, Query(alias="passage", min_length=1, max_length=80)],
    church: CurrentChurch,
    request: Request,
    session: DbSession,
    compare: Annotated[str | None, Query(max_length=16)] = None,
) -> StudyPassage:
    """A passage in the church's Bibles, and in one more to compare. The text is never changed."""
    reference = understand(request, typed)
    codes = church_bibles(session, church)
    if compare:
        if session.get(BibleTranslation, compare) is None:
            raise HTTPException(422, "That Bible is not installed.")
        codes.append(compare)
    texts = [study_text(session, code, reference) for code in dict.fromkeys(codes)]
    return StudyPassage(passage=reference.label(), texts=texts)


@router.put("/desk/{sermon_id}/sent")
def send_passages(
    data: SendPassages,
    sermon: CurrentSermon,
    church: CurrentChurch,
    request: Request,
    session: DbSession,
) -> SentPassages:
    """Puts the planned passages, and nothing else, in the list of a service. There each one waits
    for approval, like a passage that was heard."""
    service = get_service(data.service_id, church, session)
    translation = bible_for(session, church, data.language) or bible_for(session, church, "en")
    waiting = select(ScriptureDetection).where(
        ScriptureDetection.service_id == service.id, ScriptureDetection.status != "rejected"
    )
    there = {
        Reference(one.book, one.chapter, one.first_verse, one.last_verse)
        for one in session.scalars(waiting)
    }
    sent = 0
    # The operator sees the newest first, so the first passage of the sermon goes in last.
    for label in reversed(sermon.passages):
        reference = understand(request, label)
        if reference in there:
            continue
        detection = ScriptureDetection(
            service_id=service.id,
            spoken_at=utc_now(),
            found_by="operator",
            heard=label,
            language=data.language,
            certain=True,
            note=PLANNED,
            alternatives=[],
            first_understood=label,
            translation=translation,
            status="pending",
        )
        put_reference(detection, reference)
        session.add(detection)
        session.flush()  # one by one, so that they keep this order
        sent += 1
    session.commit()
    return SentPassages(sent=sent, already_there=len(sermon.passages) - sent)


def write(
    session: Session, church: Church, sermon: SermonDraft, request: Request, with_notes: bool
) -> list[Block]:
    blocks = [Block("title", sermon.title or "Sermon")]
    if sermon.preach_on:
        day = sermon.preach_on
        blocks.append(Block("details", f"{day:%A} {day.day} {day:%B %Y}"))
    blocks.append(Block("details", church.name))
    if sermon.message:
        blocks += [Block("heading", "Main message"), Block("text", sermon.message)]
    if sermon.passages:
        blocks.append(Block("heading", "Scripture"))
    codes = church_bibles(session, church) if sermon.passages else []
    for label in sermon.passages:
        reference = understand(request, label)
        for code in codes:
            text = study_text(session, code, reference)
            if text.verses:
                blocks.append(Block("passage", f"{text.label} ({text.name})", "", text.language))
            blocks += [
                Block("verse", verse.text, str(verse.number), text.language)
                for verse in text.verses
            ]
    bibles = [session.get_one(BibleTranslation, code) for code in codes]
    blocks += [Block("note", f"{bible.name}: {bible.licence}") for bible in bibles]
    if sermon.points:
        blocks.append(Block("heading", "Main points"))
        blocks += [Block("point", point) for point in sermon.points]
    parts = [
        ("Sermon", sermon.body),
        ("Application", sermon.application),
        ("Prayer", sermon.prayer),
        ("Private notes", sermon.private_notes if with_notes else ""),
    ]
    for heading, words in parts:
        if words:
            blocks.append(Block("heading", heading))
            blocks += [Block("text", line) for line in words.splitlines() if line.strip()]
    return [Block(one.kind, clean(one.text), one.lead, one.language) for one in blocks]


@router.get("/desk/{sermon_id}/file.docx")
def word_file(
    sermon: CurrentSermon,
    church: CurrentChurch,
    visitor: CurrentVisitor,
    request: Request,
    session: DbSession,
    private_notes: bool = False,
) -> Response:
    title = clean(sermon.title) or "Sermon"
    document = SermonDocument(
        title=title,
        author=clean(visitor.name),
        church=clean(church.name),
        blocks=tuple(write(session, church, sermon, request, private_notes)),
    )
    name = re.sub(r'[\\/:*?"<>|\s]+', " ", title).strip(" .") or "Sermon"
    return Response(
        write_word(document),
        media_type=WORD,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name + '.docx')}",
            "Cache-Control": "no-store",
        },
    )
