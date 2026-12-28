"""Common Sheng words, the street language of Nairobi, with their meanings.

This is a trial. sheng.json was written by hand, so a Sheng speaker must check it. Words come and
go quickly. The speech model was never trained on Sheng.
"""

import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path


@dataclass(frozen=True)
class Meaning:
    words: tuple[str, ...]  # different forms with about the same meaning
    sw: str
    en: str


@cache
def meanings() -> tuple[Meaning, ...]:
    rows = json.loads(Path(__file__).with_name("sheng.json").read_text(encoding="utf-8"))
    return tuple(Meaning(tuple(row["words"]), row["sw"], row["en"]) for row in rows)


def explain(text: str) -> list[tuple[str, Meaning]]:
    """The Sheng words in a line, each one once, in the order they were said."""
    known = {word: meaning for meaning in meanings() for word in meaning.words}
    said = dict.fromkeys(re.findall(r"\w+", text.lower()))
    return [(word, known[word]) for word in said if word in known]


@cache
def sheng_words() -> frozenset[str]:
    return frozenset(word for meaning in meanings() for word in meaning.words)
