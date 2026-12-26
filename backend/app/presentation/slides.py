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
# With two languages side by side, each has half the width and smaller letters.
SHARE_OF_EACH = 0.8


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

        cut = best_place(text, spaces, ideal, limit)
        parts.append(text[:cut])
        text = text[cut + 1 :]
    return [*parts, text]


def best_place(text: str, spaces: Sequence[int], ideal: float, limit: float) -> int:
    """The space nearest to the ideal place, unless punctuation is not much further."""

    def awkwardness(at: int) -> float:
        before = text[at - 1]
        bonus = 0.35 if before in ".;:?!" else 0.25 if before in ",”’" else 0
        return abs(at - ideal) - bonus * limit

    return min(spaces, key=awkwardness)


def divide_into(text: str, count: int) -> list[str]:
    """Cuts a verse into this many parts of similar length, or fewer if it has too few words."""
    parts = []
    for left in range(count, 1, -1):
        ideal = len(text) / left
        spaces = [at for at, letter in enumerate(text) if letter == " " and at]
        if not spaces:
            break
        cut = best_place(text, spaces, ideal, ideal)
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


def make_pairs(
    verses: Sequence[tuple[int, str]], others: Sequence[tuple[int, str]], size: TextSize
) -> tuple[list[Page], list[Page]]:
    """Divides a passage in two languages, so that both always show the same verses.

    A verse that the second Bible leaves out is missing on its side. A long verse has the same
    number of parts in both, but the languages put words in another order, so a part on one side
    can hold a few words that are on the next slide of the other.
    """
    limit = int(LETTERS[size] * SHARE_OF_EACH)
    second = dict(others)
    pages: tuple[list[Page], list[Page]] = ([], [])
    together: tuple[list[Piece], list[Piece]] = ([], [])

    def finish() -> None:
        if together[0]:
            for side in (0, 1):
                pages[side].append(tuple(together[side]))
                together[side].clear()

    for number, text in verses:
        both = (text, second.get(number, ""))
        if max(map(len, both)) > limit:
            finish()
            count = max(len(divide(one, limit)) for one in both)
            count = min(count, len(text.split()))  # the first language is on every slide
            divided = [divide_into(one, count) if one else [] for one in both]
            starts = [0, 0]
            for part in range(count):
                for side in (0, 1):
                    words = divided[side][part] if part < len(divided[side]) else ""
                    piece = Piece(number, words, starts[side])
                    pages[side].append((piece,) if words else ())
                    starts[side] += len(words) + 1
            continue
        if any(
            sum(len(piece.text) for piece in together[side]) + len(both[side]) > limit
            for side in (0, 1)
        ):
            finish()
        for side in (0, 1):
            if both[side]:
                together[side].append(Piece(number, both[side]))
    finish()
    return pages


def page_with(pages: Sequence[Page], piece: Piece) -> int:
    """The slide where these words are, after the text size changed."""
    found = 0
    for index, page in enumerate(pages):
        if (page[0].verse, page[0].start) <= (piece.verse, piece.start):
            found = index
    return found
