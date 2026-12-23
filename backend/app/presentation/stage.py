"""What each church has on its screen now.

The slide changes only when the operator presses something. Listening and scripture detection have
no way to reach this file, so they cannot replace a slide. A slide keeps its own copy of the
verses, so changing the Bible later does not change what the congregation is reading.
"""

import asyncio
import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from typing import Any, Literal

from sqlalchemy import Engine, and_, or_, select
from sqlalchemy.orm import Session

from app.models import (
    BibleTranslation,
    BibleVerse,
    ChurchImage,
    ChurchStyle,
    ProjectedSlide,
    ScriptureDetection,
    utc_now,
)
from app.presentation.slides import Page, TextSize, make_pages, page_with
from app.scripture.bible import passage
from app.scripture.parser import Reference

View = Literal["operator", "projector", "obs"]
DEFAULT_STYLE = {"theme": "night", "font": "clean", "text_size": "large"}


class StageError(Exception):
    """Something that the operator asked for cannot be shown. The message says why."""


@dataclass(frozen=True)
class Slide:
    """A passage on the screen, and which page of it is showing."""

    service_id: uuid.UUID
    detection_id: uuid.UUID | None  # empty after moving on to a verse beside the passage
    translation: str
    translation_name: str
    language: str
    book: int
    chapter: int
    verses: tuple[tuple[int, str], ...]
    pages: tuple[Page, ...]
    index: int = 0

    def label(self) -> str:
        """The verses on this page, such as "John 3:17-18"."""
        page = self.pages[self.index]
        first, last = page[0].verse, page[-1].verse
        reference = Reference(self.book, self.chapter, first, last if last > first else None)
        return reference.label(self.language)


@dataclass(eq=False)
class Watcher:
    """One open page: the dashboard, the projector window or OBS."""

    view: View
    loop: asyncio.AbstractEventLoop
    messages: asyncio.Queue[dict[str, Any]] = field(default_factory=asyncio.Queue)

    def send(self, message: dict[str, Any]) -> None:
        if not self.loop.is_closed():
            self.loop.call_soon_threadsafe(self.messages.put_nowait, message)


def read_style(session: Session, church_id: uuid.UUID) -> dict[str, Any]:
    saved = session.get(ChurchStyle, church_id)
    query = select(ChurchImage.kind, ChurchImage.version).where(ChurchImage.church_id == church_id)
    images = {kind: version for kind, version in session.execute(query)}
    style = {key: getattr(saved, key) if saved else usual for key, usual in DEFAULT_STYLE.items()}
    return {**style, "logo": images.get("logo"), "background": images.get("background")}


class Stage:
    """The screen of one church. Every open page sees the same thing."""

    def __init__(self, engine: Engine, church_id: uuid.UUID) -> None:
        self._engine = engine
        self._church_id = church_id
        self._lock = threading.RLock()
        self._watchers: list[Watcher] = []
        self._version = 0
        self._slide: Slide | None = None
        self._hidden = False
        self._record: uuid.UUID | None = None  # the row that says what is being shown
        self._previous: str | None = None
        self._next: str | None = None
        with Session(engine) as session:
            self._style = read_style(session, church_id)

    # Watching

    def state(self) -> dict[str, Any]:
        with self._lock:
            views = [watcher.view for watcher in self._watchers]
            return {
                "version": self._version,
                "slide": self._slide and self._describe(self._slide),
                "hidden": self._hidden,
                "style": self._style,
                "projectors": views.count("projector"),
                "obs": views.count("obs"),
            }

    def _describe(self, slide: Slide) -> dict[str, Any]:
        page = slide.pages[slide.index]
        return {
            "service_id": str(slide.service_id),
            "detection_id": slide.detection_id and str(slide.detection_id),
            "label": slide.label(),
            "language": slide.language,
            "translation": slide.translation,
            "translation_name": slide.translation_name,
            "pieces": [{"verse": piece.verse, "text": piece.text} for piece in page],
            "page": slide.index + 1,
            "pages": len(slide.pages),
            "previous": self._previous,
            "next": self._next,
        }

    def watch(self, view: View) -> Watcher:
        watcher = Watcher(view, asyncio.get_running_loop())
        with self._lock:
            self._watchers.append(watcher)
            self._tell()
        return watcher

    def leave(self, watcher: Watcher) -> None:
        with self._lock:
            self._watchers.remove(watcher)
            self._tell()

    def _tell(self) -> None:
        state = self.state()
        for watcher in self._watchers:
            watcher.send(state)

    # What the operator can do

    def is_showing(self, detection_id: uuid.UUID) -> bool:
        with self._lock:
            return self._slide is not None and self._slide.detection_id == detection_id

    def show(self, detection: ScriptureDetection) -> None:
        if detection.status != "approved":
            raise StageError("Approve this passage before you project it.")
        with self._changing() as session:
            reference = Reference(
                detection.book, detection.chapter, detection.first_verse, detection.last_verse
            )
            verses = passage(session, detection.translation, reference)
            slide = self._make(
                session, detection.service_id, detection.translation, verses, detection.id
            )
            self._put(session, slide, hidden=False)

    def turn(self, direction: Literal["next", "previous"], version: int) -> None:
        """Goes to the next or previous slide, and past the end of the passage to the next verse."""
        with self._changing(version) as session:
            slide = self._need_slide()
            step = 1 if direction == "next" else -1
            index = slide.index + step
            if 0 <= index < len(slide.pages):
                self._put(session, replace(slide, index=index), self._hidden)
                return
            verse = self._beside(session, slide, step)
            if verse is None:
                raise StageError("There are no more verses in this book.")
            moved = self._make(session, slide.service_id, slide.translation, [verse], None)
            if step < 0:
                moved = replace(moved, index=len(moved.pages) - 1)
            self._put(session, moved, self._hidden)

    def hide(self, hidden: bool) -> None:
        with self._changing() as session:
            self._put(session, self._need_slide(), hidden)

    def clear(self) -> None:
        with self._changing() as session:
            self._put(session, None, hidden=False)

    def restyle(self) -> None:
        """Reads the saved style again. The words that are on the screen stay on it."""
        with self._changing() as session:
            self._style = read_style(session, self._church_id)
            if self._slide:
                pages = tuple(make_pages(self._slide.verses, self._style["text_size"]))
                here = self._slide.pages[self._slide.index][0]
                slide = replace(self._slide, pages=pages, index=page_with(pages, here))
                self._put(session, slide, self._hidden)

    # How it is done

    @contextmanager
    def _changing(self, version: int | None = None) -> Iterator[Session]:
        """Saves the change and tells every open page, or changes nothing if there is a problem."""
        with self._lock, Session(self._engine) as session:
            if version is not None and version != self._version:
                raise StageError("The screen has just changed. Look at it again first.")
            before = dict(vars(self))
            try:
                yield session
                session.commit()
            except BaseException:
                vars(self).update(before)
                raise
            self._version += 1
            self._tell()

    def _need_slide(self) -> Slide:
        if self._slide is None:
            raise StageError("Nothing is on the screen.")
        return self._slide

    def _make(
        self,
        session: Session,
        service_id: uuid.UUID,
        translation: str,
        verses: list[BibleVerse],
        detection_id: uuid.UUID | None,
    ) -> Slide:
        bible = session.get_one(BibleTranslation, translation)
        if not verses:
            raise StageError(f"The {bible.name} does not have this verse.")
        words = tuple((verse.verse, verse.text) for verse in verses)
        size: TextSize = self._style["text_size"]
        return Slide(
            service_id=service_id,
            detection_id=detection_id,
            translation=translation,
            translation_name=bible.name,
            language=bible.language,
            book=verses[0].book,
            chapter=verses[0].chapter,
            verses=words,
            pages=tuple(make_pages(words, size)),
        )

    def _beside(self, session: Session, slide: Slide, step: int) -> BibleVerse | None:
        """The verse after the passage, or before it, in the same book and Bible."""
        edge = slide.verses[-1 if step > 0 else 0][0]
        if step > 0:
            side = or_(
                BibleVerse.chapter > slide.chapter,
                and_(BibleVerse.chapter == slide.chapter, BibleVerse.verse > edge),
            )
            order = (BibleVerse.chapter, BibleVerse.verse)
        else:
            side = or_(
                BibleVerse.chapter < slide.chapter,
                and_(BibleVerse.chapter == slide.chapter, BibleVerse.verse < edge),
            )
            order = (BibleVerse.chapter.desc(), BibleVerse.verse.desc())
        return session.scalar(
            select(BibleVerse)
            .where(BibleVerse.translation == slide.translation, BibleVerse.book == slide.book, side)
            .order_by(*order)
            .limit(1)
        )

    def _label_beside(self, session: Session, slide: Slide, step: int) -> str | None:
        """What the button would bring, so that the operator knows before pressing it."""
        index = slide.index + step
        if 0 <= index < len(slide.pages):
            return replace(slide, index=index).label()
        verse = self._beside(session, slide, step)
        return verse and Reference(verse.book, verse.chapter, verse.verse).label(slide.language)

    def _put(self, session: Session, slide: Slide | None, hidden: bool) -> None:
        self._keep_record(session, slide, hidden)
        self._slide, self._hidden = slide, hidden
        self._previous = slide and self._label_beside(session, slide, -1)
        self._next = slide and self._label_beside(session, slide, 1)

    def _keep_record(self, session: Session, slide: Slide | None, hidden: bool) -> None:
        """Notes which passage the congregation saw, and when. Turning a page is not a new one."""

        def passage_of(one: Slide | None, unseen: bool) -> Any:
            if one is None or unseen:
                return None
            return one.detection_id, one.translation, one.book, one.chapter, one.verses

        now_seen = passage_of(slide, hidden)
        if now_seen == passage_of(self._slide, self._hidden):
            return
        if self._record and (shown := session.get(ProjectedSlide, self._record)):
            shown.ended_at = utc_now()
        self._record = None
        if slide and now_seen:
            first, last = slide.verses[0][0], slide.verses[-1][0]
            shown = ProjectedSlide(
                service_id=slide.service_id,
                detection_id=slide.detection_id,
                translation=slide.translation,
                book=slide.book,
                chapter=slide.chapter,
                first_verse=first,
                last_verse=last if last > first else None,
            )
            session.add(shown)
            session.flush()
            self._record = shown.id


class Stages:
    """One stage for each church, so one church never sees another's slides."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._stages: dict[uuid.UUID, Stage] = {}
        self._lock = threading.Lock()

    def of(self, church_id: uuid.UUID) -> Stage:
        with self._lock:
            if church_id not in self._stages:
                self._stages[church_id] = Stage(self._engine, church_id)
            return self._stages[church_id]

    def showing(self) -> bool:
        """Is anything on any screen?"""
        with self._lock:
            return any(stage.state()["slide"] for stage in self._stages.values())

    def restyle(self) -> None:
        """Call after the whole database was replaced."""
        with self._lock:
            for stage in self._stages.values():
                stage.restyle()
