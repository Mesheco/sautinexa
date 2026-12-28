"""Tells English and Kiswahili apart, word by word, from how the words are spelled.

The Kiswahili speech model writes down the sounds of either language. The two languages use very
different letter patterns, so its spelling shows which one was spoken, and where the speaker
changed from one to the other.
"""

import json
import math
import re
from collections.abc import Collection
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Literal

Language = Literal["en", "sw"]
# What the operator can choose. "sheng" is like "auto", and also expects common Sheng words.
Listen = Literal["auto", "en", "sw", "sheng"]

# How strong the evidence must be before a change of language is believed. Names and borrowed
# words, such as "sermon ya leo", should not break a sentence into pieces.
CHANGE_COST = 6.0
# Between two pauses the speaker usually keeps to the language they were already using.
CONTEXT = 1.5
# One odd word cannot count for more than this.
WORD_LIMIT = 6.0


@dataclass(frozen=True)
class Word:
    text: str
    start: float  # seconds
    end: float


@dataclass(frozen=True)
class Span:
    """Neighbouring words in one language."""

    language: Language
    words: tuple[Word, ...]
    confidence: float  # 0.5 is a guess, 1 is certain

    @property
    def text(self) -> str:
        return " ".join(word.text for word in self.words)


@cache
def letter_patterns() -> dict[str, float]:
    path = Path(__file__).with_name("letter_patterns.json")
    return json.loads(path.read_text(encoding="utf-8"))


def evidence(word: str) -> float:
    """Above zero looks like Kiswahili, below zero looks like English."""
    letters = re.sub(r"[^a-z]", "", word.lower())
    if not letters:
        return 0.0
    table = letter_patterns()
    if known := table.get(f"={letters}"):
        return known
    marked = f"^^{letters}$"
    total = 0.0
    for end in range(3, len(marked) + 1):
        pattern = marked[end - 3 : end]
        while pattern and pattern not in table:
            pattern = pattern[1:]
        total += table.get(pattern, 0.0)
    return max(-WORD_LIMIT, min(WORD_LIMIT, total))


def confidence(total: float) -> float:
    return 1 / (1 + math.exp(-abs(total) / 2))


def find_languages(
    words: list[Word], previous: Language | None = None, sheng: Collection[str] = ()
) -> list[Span]:
    """Splits the words where the language changes. Finds the best split overall (Viterbi).

    Words in "sheng" count as Kiswahili, however they are spelled.
    """
    if not words:
        return []
    scores = [WORD_LIMIT if word.text in sheng else evidence(word.text) for word in words]
    context = {None: 0.0, "sw": CONTEXT, "en": -CONTEXT}[previous]
    best = {"en": -context / 2, "sw": context / 2}
    paths: dict[str, list[Language]] = {"en": [], "sw": []}
    for score in scores:
        gain = {"en": -score / 2, "sw": score / 2}
        new_best, new_paths = {}, {}
        for language, other in (("en", "sw"), ("sw", "en")):
            source = language if best[language] >= best[other] - CHANGE_COST else other
            cost = 0 if source == language else CHANGE_COST
            new_best[language] = best[source] - cost + gain[language]
            new_paths[language] = [*paths[source], language]
        best, paths = new_best, new_paths
    path = paths["sw" if best["sw"] > best["en"] else "en"]

    spans, start = [], 0
    for end in range(1, len(words) + 1):
        if end == len(words) or path[end] != path[start]:
            total = sum(scores[start:end]) + (context if len(set(path)) == 1 else 0)
            spans.append(Span(path[start], tuple(words[start:end]), confidence(total)))
            start = end
    return spans
