"""Follows a sermon line by line, and reports the scripture in it."""

from dataclasses import dataclass, replace
from typing import Literal

from app.scripture.bible import Library
from app.scripture.parser import Place, Reference, find_references
from app.scripture.quotes import Verse, split_words
from app.speech.language import Language

# A quotation is often split by pauses, so a few earlier words are looked at again.
WINDOW = 45
# Quotations that match less closely than this may be a paraphrase.
CLOSE_MATCH = 0.8
# Below this strength a few words match, but a preacher may be using them without quoting.
CLEAR_MATCH = 45
# Repeating one of the latest passages does not need another card.
REMEMBERED = 6


@dataclass(frozen=True)
class Found:
    reference: Reference
    found_by: Literal["reference", "quotation"]
    heard: str
    certain: bool
    note: str = ""
    alternatives: tuple[Reference, ...] = ()


class ScriptureFinder:
    """One for each press of Start listening."""

    def __init__(self, library: Library, place: Place | None = None) -> None:
        self._library = library
        self._place = place
        self._words: list[str] = []
        self._language: Language | None = None
        self._recent: list[Reference] = []

    def find(self, text: str, language: Language) -> list[Found]:
        found = []
        mentions, self._place = find_references(text, self._library.verses, self._place)
        for number, mention in enumerate(mentions):
            # "In Romans chapter 8 we read verse 31" needs one card, not another for the chapter.
            if mention.reference.first is None and any(
                (later.reference.book, later.reference.chapter)
                == (mention.reference.book, mention.reference.chapter)
                for later in mentions[number + 1 :]
            ):
                continue
            # A repeated chapter is not news. A verse in that chapter is.
            if mention.reference in self._recent:
                continue
            self._remember(mention.reference)
            found.append(
                Found(
                    mention.reference,
                    "reference",
                    mention.heard,
                    mention.certain,
                    mention.note,
                    mention.alternatives,
                )
            )
        quoted = self._quotation(text, language)
        if quoted:
            found.append(quoted)
        return found

    def _quotation(self, text: str, language: Language) -> Found | None:
        if language != self._language:
            self._words, self._language = [], language
        new = split_words(text)
        self._words = [*self._words, *new][-max(WINDOW, len(new)) :]
        # The line by itself too, because unusual words just before a quotation can hide it.
        quotes = self._library.quotes[language]
        earlier = len(self._words) - len(new)
        whole, alone = quotes.find(self._words), quotes.find(new) if earlier else None
        if alone and (whole is None or alone.strength > whole.strength):
            whole = replace(alone, ended=alone.ended + earlier)
        quote = whole
        if not quote:
            return None
        self._words = self._words[quote.ended :]  # so the same words are not reported twice
        possible = [quote.verse, *quote.others]
        if any(covers(recent, verse) for recent in self._recent for verse in possible):
            return None
        reference = as_reference(quote.verse)
        self._remember(reference)
        close = quote.agreement >= CLOSE_MATCH
        if quote.others:
            note = "Other verses have almost the same words."
        elif not close:
            note = "The words are similar, but not the same. It may be a paraphrase."
        elif quote.strength < CLEAR_MATCH:
            note = "Only a few words match. It may not be a quotation."
        else:
            note = ""
        return Found(
            reference,
            "quotation",
            text,
            not note,
            note,
            tuple(as_reference(verse) for verse in quote.others),
        )

    def _remember(self, reference: Reference) -> None:
        self._recent = [*self._recent, reference][-REMEMBERED:]


def as_reference(verse: Verse) -> Reference:
    return Reference(verse.book, verse.chapter, verse.number)


def covers(reference: Reference, verse: Verse) -> bool:
    if (reference.book, reference.chapter) != (verse.book, verse.chapter):
        return False
    first = reference.first or 1
    last = reference.last or reference.first or 999
    return first <= verse.number <= last
