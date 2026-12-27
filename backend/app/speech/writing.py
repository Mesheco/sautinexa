"""Gives Kiswahili its full stops, commas and capitals, which the Kiswahili model does not write.

It never adds, removes or changes a word. A small model proposes the marks. A full stop inside a
line must also look right to a second check, made by tools/build_punctuation.py, because a sentence
that is cut in two is harder to read than a long one.
"""

import re
from collections.abc import Container
from pathlib import Path

import numpy as np

from app.scripture.books import BOOKS
from app.speech.marks import MarksModel

WEIGHTS = Path(__file__).with_name("kiswahili_writing.npz")
STOPS = (".", "?")
DOUBTFUL = -3.0  # full stops with a lower score are left out
JOINED = -5.0  # the same between two lines, where the pause already makes a full stop likely
NEARBY = 30  # words on each side that are looked at when two lines are joined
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
# The counted texts often use these in names and titles, or first in a quotation, as in "Nenda".
# Alone they are ordinary words.
ORDINARY = frozenset(
    "kanisa chuo umoja jamhuri dola kombe katibu radio tume ghuba sanduku band area villa liga "
    "duma luteni kamishna usultani tema wasafi diplomasia kitivo kurugenzi harambee makaburu "
    "mapapa wakomunisti mtangamano udiwani usimamiaji darajani futa shua kielezo rupia polo "
    "pound banana hamali mpagani upapa mlingoti ufa kala uli sini wasaki sheikh wapagani "
    "kipagani nana nenda nendeni kukutania waambie mwambie njooni usiogope msiogope msiwaogope "
    "usiwaogope laiti tazameni piga ningependa asante leta mleteni keti songa tupe shetri "
    "nyamaza nakupenda nampenda ingia yatosha watubu usiue chagua usizini uza rudi mtungi toto "
    "masharubu amini tutume tubali peponi umebarikiwa tunapanda bomoa vaa tukani usiharibu "
    "usimfunge unganisha tuangukieni nimeondoa msichochee taamuli yadai tumemmeza sahau "
    "msiwaguse alipopaa unazungumza tii yatie imenti masifu cheche unasema yadua kauka age al "
    "bee best black can city don ed end fan for fund gang go got harbor home in is it lady le "
    "let li life love man me music my no of one para pop red school sir so society st state the "
    "town we white wind wing world you your".split()
)
TITLES = {"kanisa katoliki": "Kanisa", "kanisa anglikana": "Kanisa", "jamhuri ya": "Jamhuri"}
BOOK_NAMES = {book.kiswahili.lstrip("123 ").lower() for book in BOOKS}
VERBS = ("tu", "ku", "hu", "ha", "zi", "vi", "ana", "wana", "nina", "nime", "nita", "nili")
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


def plain_words(text: str) -> list[str]:
    return [word.strip(",.?").lower() for word in text.split()]


class Writer:
    def __init__(self) -> None:
        self._model = MarksModel()
        with np.load(WEIGHTS) as data:
            names = data["clues"].tobytes().decode("utf-8").split("\n")
            self._stops = dict(zip(names, (data["weights"] / 100).tolist(), strict=True))
            self._start = float(data["start"])
            written = data["capitals"].tobytes().decode("utf-8").split("\n")
        self._capitals = {
            word: way
            for word, way in (line.split("\t") for line in written)
            if len(word) > 1 and word not in ORDINARY
        } | TITLES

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

    def join(self, before: str, after: str, known: Container[str]) -> tuple[str, str]:
        """Takes away the full stop and the capital where a pause was not the end of a sentence.

        Each line is written before the next one is heard, so only now can this be told. A first
        word that is not known may be a name, and keeps its capital.
        """
        if before.endswith("?") or not before or not after:
            return before, after
        first, second = plain_words(before)[-NEARBY:], plain_words(after)[:NEARBY]
        words, at = first + second, len(first) - 1
        if before.endswith("."):
            if not (first[-1] in PASSAGE and second[0] in PASSAGE):
                since = len(re.split(r"[.?] ", before)[-1].split())
                likely = self._start + sum(
                    self._stops.get(clue, 0.0) for clue in clues(words, at, since)
                )
                mark = self._model.marks(words)[at]
                if mark in STOPS or likely > JOINED:
                    return before, after
                before = before[:-1] + mark
            else:
                before = before[:-1]
        start = after.split()[0]
        name = second[0] not in known and not second[0].startswith(VERBS)
        if self.capital(second, 0) or name:
            return before, after
        return before, start[0].lower() + after[1:]

    def capital(self, words: list[str], at: int) -> str | None:
        """How this word is usually written, when that is not in small letters."""
        word, after = [*words[at : at + 2], ""][:2]
        if word in BOOK_NAMES and after in ("sura", "mlango"):
            return word.capitalize()
        pair = f"{word} {after}"
        return self._capitals.get(pair) or self._capitals.get(word)
