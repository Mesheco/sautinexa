"""The Bibles on this computer: loading them into the database, and looking up passages.

All Bible text comes from the files in the "bibles" folder. bibles.json lists each one with its
licence. Nothing here can write or change a verse.
"""

import hashlib
import json
import logging
import re
import threading
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Engine, delete, func, insert, inspect, select
from sqlalchemy.orm import Session

from app.models import BibleTranslation, BibleVerse, Church
from app.scripture.parser import Reference
from app.scripture.quotes import QuoteFinder, Verse
from app.speech.language import Language

logger = logging.getLogger(__name__)

# For reading and comparing. Listening does not search them for quotations, because the other
# English Bibles have nearly the same words, and more of them would make it slower.
READING_ONLY = ("YLT", "DBY", "RV", "WBS", "FBV")


def load_bibles(engine: Engine, folder: Path) -> None:
    """Copies new or corrected Bibles from the folder into the database. Does nothing if they
    are already there."""
    if not inspect(engine).has_table(BibleVerse.__tablename__):
        return  # the database has not been updated yet, and the health check says so
    listed = json.loads((folder / "bibles.json").read_text(encoding="utf-8"))
    with Session(engine) as session:
        for order, bible in enumerate(listed):
            data = (folder / bible["file"]).read_bytes()
            version = hashlib.sha256(data).hexdigest()
            saved = session.get(BibleTranslation, bible["code"])
            details = {key: bible[key] for key in ("name", "language", "licence", "source")}
            if saved is None:
                saved = BibleTranslation(code=bible["code"], version="")
                session.add(saved)
            for key, value in details.items():
                setattr(saved, key, value)
            saved.sort_order = order
            if saved.version != version:
                rows = [
                    {
                        "translation": bible["code"],
                        "book": int(book),
                        "chapter": int(chapter),
                        "verse": int(verse),
                        "text": text,
                    }
                    for book, chapter, verse, text in (
                        line.split("\t") for line in data.decode("utf-8").splitlines()
                    )
                ]
                saved.version = version
                session.flush()
                session.execute(delete(BibleVerse).where(BibleVerse.translation == bible["code"]))
                session.execute(insert(BibleVerse), rows)
                logger.info("Loaded %s, %s verses", bible["name"], len(rows))
        session.commit()


def passage(session: Session, translation: str, reference: Reference) -> list[BibleVerse]:
    """The exact text of a passage. Verses that this translation leaves out are not returned."""
    query = select(BibleVerse).where(
        BibleVerse.translation == translation,
        BibleVerse.book == reference.book,
        BibleVerse.chapter == reference.chapter,
    )
    if reference.first:
        query = query.where(
            BibleVerse.verse.between(reference.first, reference.last or reference.first)
        )
    return list(session.scalars(query.order_by(BibleVerse.verse)))


def search(session: Session, translation: str, words: str, limit: int = 20) -> list[BibleVerse]:
    """Verses that contain all the words, those with the exact phrase first."""
    wanted = re.findall(r"[^\W_]+", words.lower())
    if not any(len(word) > 2 for word in wanted):
        return []  # "a" or "na" alone would match half the Bible
    query = select(BibleVerse).where(BibleVerse.translation == translation)
    for word in wanted:
        query = query.where(BibleVerse.text.icontains(word, autoescape=True))
    query = query.order_by(BibleVerse.book, BibleVerse.chapter, BibleVerse.verse)
    found = []
    for verse in session.scalars(query):
        # The database also finds "art" inside "heart", so compare whole beginnings of words.
        text = " " + " ".join(re.findall(r"[^\W_]+", verse.text.lower()))
        if all(f" {word}" in text for word in wanted):
            found.append((f" {' '.join(wanted)}" not in text, verse))
    found.sort(key=lambda pair: pair[0])
    return [verse for _, verse in found[:limit]]


def bible_for(session: Session, church: Church, language: str) -> str | None:
    """The code of the Bible that this church shows for a language."""
    chosen = church.english_bible if language == "en" else church.kiswahili_bible
    return chosen or session.scalar(
        select(BibleTranslation.code)
        .where(BibleTranslation.language == language)
        .order_by(BibleTranslation.sort_order)
        .limit(1)
    )


@dataclass(frozen=True)
class Library:
    """What finding scripture needs, kept in memory so that it is quick."""

    verses: dict[tuple[int, int], int]  # the last verse of each chapter
    quotes: dict[Language, QuoteFinder]


class LibraryShelf:
    """Prepares the library the first time it is needed, which takes a few seconds."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._library: Library | None = None
        self._lock = threading.Lock()

    def chapters(self) -> dict[tuple[int, int], int]:
        """Enough to check a typed reference, without preparing the quotations."""
        if self._library:
            return self._library.verses
        with Session(self._engine) as session:
            query = select(BibleVerse.book, BibleVerse.chapter, func.max(BibleVerse.verse)).where(
                BibleVerse.translation.not_in(READING_ONLY)
            )
            grouped = query.group_by(BibleVerse.book, BibleVerse.chapter)
            return {(book, chapter): last for book, chapter, last in session.execute(grouped)}

    def open(self) -> Library:
        with self._lock:
            if self._library is None:
                chapters = self.chapters()
                quotes: dict[Language, QuoteFinder] = {}
                with Session(self._engine) as session:
                    for language in ("en", "sw"):
                        query = (
                            select(
                                BibleVerse.book,
                                BibleVerse.chapter,
                                BibleVerse.verse,
                                BibleVerse.text,
                            )
                            .join(BibleTranslation)
                            .where(
                                BibleTranslation.language == language,
                                BibleTranslation.code.not_in(READING_ONLY),
                            )
                        )
                        quotes[language] = QuoteFinder(
                            [
                                (Verse(book, chapter, verse), text)
                                for book, chapter, verse, text in session.execute(query)
                            ]
                        )
                self._library = Library(chapters, quotes)
            return self._library
