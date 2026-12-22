"""Divides a passage into slides that can be read from the back of the church.

It only chooses where to divide. The words stay exactly as they are in the Bible.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

TextSize = Literal["medium", "large", "extra"]
# About how many letters fit on a slide at each text size.
LETTERS: dict[TextSize, int] = {"medium": 420, "large": 280, "extra": 180}


@dataclass(frozen=True)
class Piece:
    """A verse, or a part of one that is too long for a slide."""

    verse: int
    text: str
    start: int = 0  # how far into the verse this part begins


Page = tuple[Piece, ...]


def divide(text: str, limit: int) -> list[str]:
    """Cuts a long verse between words, at punctuation where possible, into similar lengths."""
    parts = []
    while len(text) > limit:
        ideal = len(text) / math.ceil(len(text) / limit)
        spaces = [at for at, letter in enumerate(text[: limit + 1]) if letter == " " and at]
        if not spaces:
            break  # one enormous word, which the projector makes smaller

        def awkwardness(at: int, ideal: float = ideal, text: str = text) -> float:
            before = text[at - 1]
            bonus = 0.35 if before in ".;:?!" else 0.25 if before in ",”’" else 0
            return abs(at - ideal) - bonus * limit

        cut = min(spaces, key=awkwardness)
        parts.append(text[:cut])
        text = text[cut + 1 :]
    return [*parts, text]


def make_pages(verses: Sequence[tuple[int, str]], size: TextSize) -> list[Page]:
    """Puts short verses together, and gives each part of a long verse its own slide."""
    limit = LETTERS[size]
    pages: list[Page] = []
    together: list[Piece] = []

    def finish() -> None:
        if together:
            pages.append(tuple(together))
            together.clear()

    for number, text in verses:
        if len(text) > limit:
            finish()
            start = 0
            for part in divide(text, limit):
                pages.append((Piece(number, part, start),))
                start += len(part) + 1
            continue
        if sum(len(piece.text) for piece in together) + len(text) > limit:
            finish()
        together.append(Piece(number, text))
    finish()
    return pages


def page_with(pages: Sequence[Page], piece: Piece) -> int:
    """The slide where these words are, after the text size changed."""
    found = 0
    for index, page in enumerate(pages):
        if (page[0].verse, page[0].start) <= (piece.verse, piece.start):
            found = index
    return found
