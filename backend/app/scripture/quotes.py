"""Finds verses that are being quoted, by comparing the transcript with real Bible text.

It looks for verses that share unusual words with the speech, then lines the words up in order.
It only says which verse was probably quoted. The text on screen always comes from the database.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass

import numpy as np

from app.scripture.books import spell
from app.scripture.numbers import distance

# How strong a match must be. One point is one word that half of all verses contain, and a word
# that only one verse in a thousand contains is worth ten.
NEEDED = 28.0
FEWEST_WORDS = 5  # three unusual words can meet by chance
# A weaker verse is offered as another possibility when it comes this close to the best one.
CLOSE = 0.85
COMMON = 0.05  # words in more verses than this are too common to search with
SKIP = 2.5  # what a missing, extra or different word costs
CANDIDATES = 12


@dataclass(frozen=True)
class Verse:
    book: int
    chapter: int
    number: int


@dataclass(frozen=True)
class Quote:
    verse: Verse
    strength: float
    agreement: float  # how many of the words between the first and last match were the same
    words: int  # how many words matched
    ended: int  # the position in the speech after the last matching word
    others: tuple[Verse, ...] = ()


def split_words(text: str) -> list[str]:
    return spell(re.sub(r"[-–—/]", " ", text)).split()


class QuoteFinder:
    """Every verse of one language, from one or more translations."""

    def __init__(self, verses: list[tuple[Verse, str]]) -> None:
        self._verses = [verse for verse, _ in verses]
        self._texts = [split_words(text) for _, text in verses]
        found: dict[str, list[int]] = {}
        for number, words in enumerate(self._texts):
            for word in set(words):
                found.setdefault(word, []).append(number)
        total = max(1, len(verses))
        self._worth = {word: math.log2(total / len(where)) for word, where in found.items()}
        self._where = {
            word: np.array(where, dtype=np.int32)
            for word, where in found.items()
            if len(where) <= max(3, COMMON * total)
        }

    def find(self, words: list[str]) -> Quote | None:
        """The verse that these spoken words quote, if the match is strong enough."""
        scores = np.zeros(len(self._verses), dtype=np.float32)
        for word in Counter(words):
            if word in self._where:
                scores[self._where[word]] += self._worth[word]
        count = min(CANDIDATES, len(scores))
        if not count:
            return None
        best: dict[Verse, Quote] = {}
        for number in np.argpartition(scores, -count)[-count:]:
            if scores[number] < NEEDED / 3:
                continue
            quote = self._compare(words, int(number))
            if quote.words >= FEWEST_WORDS and (
                quote.verse not in best or quote.strength > best[quote.verse].strength
            ):
                best[quote.verse] = quote
        ranked = sorted(best.values(), key=lambda quote: -quote.strength)
        if not ranked or ranked[0].strength < NEEDED:
            return None
        top = ranked[0]
        others = tuple(q.verse for q in ranked[1:] if q.strength >= CLOSE * top.strength)
        return Quote(top.verse, top.strength, top.agreement, top.words, top.ended, others[:4])

    def _compare(self, spoken: list[str], number: int) -> Quote:
        """Lines up the spoken words with one verse, and keeps the best matching stretch."""
        text = self._texts[number]
        worth = [max(0.5, self._worth[word]) for word in text]
        # Each cell: strength, matched words, and where the stretch started in both texts.
        empty = (0.0, 0, 0, 0)
        above = [empty] * (len(text) + 1)
        best, best_end = empty, (0, 0)
        for i, word in enumerate(spoken, 1):
            row = [empty]
            for j, other in enumerate(text, 1):
                before = above[j - 1]
                likeness = alike(word, other)
                gain = worth[j - 1] * likeness if likeness else -SKIP
                start = before if before[0] > 0 else (0.0, 0, i - 1, j - 1)
                cell = (start[0] + gain, start[1] + (likeness > 0), start[2], start[3])
                for side in (above[j], row[j - 1]):
                    if side[0] - SKIP > cell[0]:
                        cell = (side[0] - SKIP, *side[1:])
                if cell[0] <= 0:
                    cell = empty
                row.append(cell)
                if cell[0] > best[0]:
                    best, best_end = cell, (i, j)
            above = row
        strength, matched, spoken_start, text_start = best
        longest = max(1, best_end[0] - spoken_start, best_end[1] - text_start)
        return Quote(self._verses[number], strength, matched / longest, matched, best_end[0])


def alike(spoken: str, written: str) -> float:
    """1 for the same word, less for a word with one wrong letter, 0 for a different word."""
    if spoken == written:
        return 1.0
    if len(spoken) < 5 or len(written) < 5 or abs(len(spoken) - len(written)) > 1:
        return 0.0
    if spoken[0] != written[0] and spoken[-1] != written[-1]:
        return 0.0
    return 0.7 if distance(spoken, written, 1) <= 1 else 0.0
