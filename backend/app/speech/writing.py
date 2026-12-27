"""Gives Kiswahili its full stops, commas and capitals, which the Kiswahili model does not write.

It never adds, removes or changes a word. A small model proposes the marks. A full stop inside a
line must also look right to a second check, made by tools/build_punctuation.py, because a sentence
that is cut in two is harder to read than a long one.
"""

import re
from pathlib import Path

import numpy as np

from app.scripture.books import BOOKS
from app.speech.marks import MarksModel

WEIGHTS = Path(__file__).with_name("kiswahili_writing.npz")
STOPS = (".", "?")
DOUBTFUL = -3.0  # full stops with a lower score are left out
LONG = 12  # sentences longer than this are all treated alike

# These belong together in "Yohana sura ya tatu mstari wa kumi na sita", so no mark comes between.
PASSAGE = frozenset(
    "sura mstari mistari aya kifungu hadi mpaka ya wa na sifuri moja kwanza mbili pili tatu nne "
    "tano sita saba nane tisa kumi ishirini thelathini arobaini hamsini sitini sabini themanini "
    "tisini mia".split()
)
# A sentence never ends with these, so a pause after one of them is not the end.
UNFINISHED = frozenset(
    "na ya wa za la cha vya kwa ni kama kwamba lakini au katika kwenye hadi mpaka kuwa pia ili "
    "bali wala ikiwa kwani".split()
)
BOOK_NAMES = {book.kiswahili.lstrip("123 ").lower() for book in BOOKS}
QUESTION = re.compile(r"(je|kwa nini|mbona)\b")


def clues(words: list[str], at: int, since: int) -> list[str]:
    """What says whether a mark comes after this word. The words are in small letters."""
    before = words[at - 1] if at else ""
    word = words[at]
    after = words[at + 1] if at + 1 < len(words) else ""
    later = words[at + 2] if at + 2 < len(words) else ""
    return [
        f"a{word}",
        f"b{after}",
        f"c{later}",
        f"d{before}",
        f"e{word} {after}",
        f"f{after} {later}",
        f"g{before} {word}",
        f"h{min(since, LONG)}",
    ]


class Writer:
    def __init__(self) -> None:
        self._model = MarksModel()
        with np.load(WEIGHTS) as data:
            names = data["clues"].tobytes().decode("utf-8").split("\n")
            self._stops = dict(zip(names, (data["weights"] / 100).tolist(), strict=True))
            self._start = float(data["start"])
            written = data["capitals"].tobytes().decode("utf-8").split("\n")
        self._capitals = dict(line.split("\t") for line in written)

    def marks(self, words: list[str]) -> list[str]:
        """The mark after each word, or an empty text. The words are in small letters."""
        found = self._model.marks(words)
        since = 0
        for at in range(len(words) - 1):
            since += 1
            if words[at] in PASSAGE and words[at + 1] in PASSAGE:
                found[at] = ""
            elif found[at] in STOPS:
                likely = self._start + sum(
                    self._stops.get(clue, 0.0) for clue in clues(words, at, since)
                )
                if likely < DOUBTFUL:
                    found[at] = ""
                else:
                    since = 0
        if found:
            last = found[-1] if found[-1] in STOPS else "."
            found[-1] = "" if words[-1] in UNFINISHED else last
        return found

    def write(self, text: str) -> str:
        words = text.split()
        plain = [word.lower() for word in words]
        written, start = [], 0
        for at, mark in enumerate(self.marks(plain)):
            word = self.capital(plain, at) or words[at]
            if at == start:
                word = word[0].upper() + word[1:]
            if mark in STOPS:
                if QUESTION.match(" ".join(plain[start : at + 1])):
                    mark = "?"
                start = at + 1
            written.append(word + mark)
        return " ".join(written)

    def capital(self, words: list[str], at: int) -> str | None:
        """How this word is usually written, when that is not in small letters."""
        word, after = [*words[at : at + 2], ""][:2]
        if word in BOOK_NAMES and after in ("sura", "mlango"):
            return word.capitalize()
        pair = f"{word} {after}"
        return self._capitals.get(pair) or self._capitals.get(word)
