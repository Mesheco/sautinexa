"""Counts the difference between what was read aloud and what SautiNexa wrote."""

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal

from app.scripture.parser import Reference


@dataclass(frozen=True)
class Step:
    """One word, or two when another word was written in its place."""

    kind: Literal["same", "changed", "missed", "added"]
    said: str = ""
    heard: str = ""


def words_of(text: str) -> list[str]:
    """Capital letters, punctuation and hyphens do not count as mistakes."""
    text = unicodedata.normalize("NFKC", text).lower()
    return re.sub(r"[^\w\s]|_", " ", re.sub(r"['’]", "", text)).split()


def compare(said: list[str], heard: list[str]) -> list[Step]:
    """The smallest number of changes that turns one into the other, word by word."""
    rows = [list(range(len(heard) + 1))]
    for i, word in enumerate(said, 1):
        above, row = rows[-1], [i]
        for j, other in enumerate(heard, 1):
            row.append(min(above[j - 1] + (word != other), above[j] + 1, row[j - 1] + 1))
        rows.append(row)

    steps = []
    i, j = len(said), len(heard)
    while i or j:
        here = rows[i][j]
        if i and j and here == rows[i - 1][j - 1] + (said[i - 1] != heard[j - 1]):
            i, j = i - 1, j - 1
            kind = "same" if said[i] == heard[j] else "changed"
            steps.append(Step(kind, said[i], heard[j]))
        elif i and here == rows[i - 1][j] + 1:
            i -= 1
            steps.append(Step("missed", said=said[i]))
        else:
            j -= 1
            steps.append(Step("added", heard=heard[j]))
    return steps[::-1]


def mistakes(steps: list[Step]) -> int:
    """Divided by the number of words that were said, this is the word error rate."""
    return sum(step.kind != "same" for step in steps)


def count_passages(
    expected: tuple[Reference, ...], found: list[Reference]
) -> tuple[list[Reference], list[Reference]]:
    """The passages that were found, and the ones that nobody said.

    A pause can make "Romans chapter eight" arrive before its verse. That is not a wrong passage.
    """
    chapters = {(one.book, one.chapter) for one in expected}
    wrong = [
        one
        for one in dict.fromkeys(found)
        if one not in expected and not (one.first is None and (one.book, one.chapter) in chapters)
    ]
    return [one for one in expected if one in found], wrong
