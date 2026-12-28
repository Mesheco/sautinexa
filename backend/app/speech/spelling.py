"""Chooses real Kiswahili words from the letters that the Kiswahili model thinks it heard.

The model writes each sound by itself, so "ikikua" can become "kikua". It is often unsure between
a few letters. This looks at all of them, and prefers those that make known words in a likely order.
A word that is not in the list can still be written, when the sound is clear enough.
"""

import math
from collections.abc import Collection, Sequence
from functools import lru_cache
from pathlib import Path

import numpy as np

# How words that people really use were counted: see tools/build_words.py.
WORDS = Path(__file__).with_name("kiswahili_words.npz")

# Chosen on 60 recordings, and then checked on others. See docs/phase-9-report.md.
WORD_WEIGHT = 0.3  # how much a likely word counts, compared with the sound
WORD_BONUS = 2.0  # without it, joining two words into one would always win
UNKNOWN_WORD = -24.0  # the likelihood, as a logarithm, of a word that is not in the list

PATHS = 24  # how many spellings are followed at the same time
CHOICES = 10  # how many letters are looked at in each moment
UNLIKELY = -9.0
SILENCE = -0.005  # when the model is this sure of no new letter, nothing else is looked at
NEVER = -1e18

# Sounds that are easily taken for each other, as in "arthini" for "ardhini".
ALIKE = (
    "th dh,th z,dh z,th s,r l,s sh,j ch,b mb,d nd,g ng,k g,p b,t d,e i,o u,a e,f v,gh g,kh h,kh k,"
    "m mw,n ny,z s,nj j,nz z,m n"
)
SWAPS = [tuple(pair.split()) for pair in ALIKE.split(",")]
SWAPS += [(second, first) for first, second in SWAPS]
WEAK = "hwy"  # often dropped, or heard where nobody said them
VOWELS = "aeiou"
SHORTEST = 4  # letters. Shorter words are like too many others
USED = 5  # how often a word must have been counted before it may replace another

# How a Kiswahili verb is built: who does it, when, and to whom, before a stem such as "samehe".
WHO = "ni u a tu m wa i ya li ki vi zi ku pa si ha hatu ham hawa hai hu".split()
WHEN = ["", *"na li ta me ka ki nge ngali ja si".split()]
WHOM = ["", *"ni ku mw m wa tu i u ya li ki vi zi ji".split()]
VERB_STARTS = {who + when + whom for who in WHO for when in WHEN for whom in WHOM}
COMMON = 10  # how often "kusamehe" was counted, before "samehe" is taken for a stem

SHENG_COUNT = 20  # as if each Sheng word had been counted this often
SHENG_WORD = -10.0  # its likelihood, as a logarithm. That is like a fairly common word

Moment = list[tuple[int, float]]  # letters with their likelihood, the best first


def add(a: float, b: float) -> float:
    """Adds two likelihoods that are given as logarithms."""
    high, low = max(a, b), min(a, b)
    return high if low <= NEVER / 2 else high + math.log1p(math.exp(low - high))


class WordList:
    """How often each word, and each pair of words, was used."""

    def __init__(self, path: Path = WORDS) -> None:
        with np.load(path) as data:
            words = data["words"].tobytes().decode("utf-8").split("\n")
            self._counts = data["counts"].tolist()
            self._pairs = np.cumsum(data["pair_steps"])  # first word * number of words + second
            self._pair_counts = data["pair_counts"]
            self._total = int(data["total"])
        self._numbers = {word: number for number, word in enumerate(words)}
        self._stems = {
            word[2:]
            for word, count in zip(words, self._counts, strict=True)
            if word.startswith("ku") and len(word) > 5 and word[-1] in VOWELS and count >= COMMON
        }
        firsts = self._pairs // len(words)
        self._followers = np.bincount(firsts, minlength=len(words)).tolist()
        self._followed = np.bincount(firsts, self._pair_counts, minlength=len(words)).tolist()
        self.likelihood = lru_cache(100_000)(self._likelihood)

    def __contains__(self, word: str) -> bool:
        return word in self._numbers

    def count(self, word: str) -> int:
        number = self._numbers.get(word)
        return 0 if number is None else self._counts[number]

    def is_verb(self, word: str) -> bool:
        """Every verb has thousands of forms, and many real ones are not in the list."""
        for at in range(1, len(word) - 3):
            stem = word[at:]
            if (
                word[:at] in VERB_STARTS
                and (
                    stem in self._stems
                    or (stem[-1] == "e" and f"{stem[:-1]}a" in self._stems)
                    # "hatuchoki", but never "tusichoki"
                    or (stem[-1] == "i" and word[:2] in ("ha", "hu", "si"))
                    and f"{stem[:-1]}a" in self._stems
                )
            ):
                return True
        return False

    def _likelihood(self, before: str, word: str) -> float:
        """As a logarithm. An empty word before means that the sentence starts here."""
        number = self._numbers.get(simple(word))
        if number is None:
            return UNKNOWN_WORD
        alone = self._counts[number] / self._total
        first = self._numbers.get(simple(before))
        if first is None or not self._followed[first]:
            return math.log(alone)
        pair = first * len(self._numbers) + number
        at = int(np.searchsorted(self._pairs, pair))
        found = at < len(self._pairs) and self._pairs[at] == pair
        count = int(self._pair_counts[at]) if found else 0
        # A word that many different words follow says little about the next one.
        kinds, times = self._followers[first], self._followed[first]
        return math.log((count + kinds * alone) / (times + kinds))


class WithSheng:
    """The Kiswahili word list with the words of sheng.json added.

    We have no recordings or counted texts of Sheng, so all its words are taken as equally likely.
    """

    def __init__(self, words: WordList, sheng: Collection[str]) -> None:
        self._words = words
        self._sheng = sheng

    def __contains__(self, word: str) -> bool:
        return word in self._sheng or word in self._words

    def count(self, word: str) -> int:
        return max(self._words.count(word), SHENG_COUNT if word in self._sheng else 0)

    def is_verb(self, word: str) -> bool:
        return self._words.is_verb(word)

    def likelihood(self, before: str, word: str) -> float:
        known = self._words.likelihood(before, word)
        return max(known, SHENG_WORD) if simple(word) in self._sheng else known


def simple(word: str) -> str:
    return "".join(letter for letter in word.lower() if letter.isalnum())


def likely_letters(scores: np.ndarray, nothing: Sequence[int]) -> list[Moment]:
    """Keeps only the best letters of each moment. "nothing" are the numbers that mean no letter."""
    scores = scores - np.logaddexp.reduce(scores, axis=1, keepdims=True)
    silence = np.logaddexp.reduce(scores[:, list(nothing)], axis=1)
    scores[:, list(nothing)] = -np.inf
    best = np.argpartition(-scores, CHOICES, axis=1)[:, :CHOICES]
    moments = []
    for row, quiet, choices in zip(scores, silence.tolist(), best.tolist(), strict=True):
        letters = [(letter, float(row[letter])) for letter in choices if row[letter] > UNLIKELY]
        moments.append([(nothing[0], quiet), *sorted(letters, key=lambda one: -one[1])])
    return moments


def spell(moments: list[Moment], letters: Sequence[str], words: WordList | WithSheng) -> str:
    """Follows the most likely spellings from the first moment to the last."""

    def value(text: str) -> float:
        before, _, word = text.rpartition(" ")
        return WORD_WEIGHT * words.likelihood(before.rpartition(" ")[2], word) + WORD_BONUS

    # For each spelling: its likelihood when the last moment was silent, and when it was a letter,
    # then the value of its words, and the number of its last letter.
    paths = {"": (0.0, NEVER, 0.0, -1)}
    for moment in moments:
        silence = moment[0][1]
        longer: dict[str, tuple[float, float, float, int]] = {}

        def reach(text: str, quiet: float, spoken: float, value: float, last: int) -> None:
            if known := longer.get(text):  # noqa: B023
                quiet, spoken = add(quiet, known[0]), add(spoken, known[1])
            longer[text] = (quiet, spoken, value, last)  # noqa: B023

        for text, (quiet, spoken, worth, last) in paths.items():
            total = add(quiet, spoken)
            reach(text, total + silence, NEVER, worth, last)
            if silence > SILENCE:
                continue
            for number, likelihood in moment[1:]:
                before = total
                if number == last:
                    # The same sound going on. Only a silence between makes it a second letter.
                    reach(text, NEVER, spoken + likelihood, worth, last)
                    before = quiet
                if before <= NEVER / 2:
                    continue
                letter = letters[number]
                if letter != " ":
                    reach(text + letter, NEVER, before + likelihood, worth, number)
                elif text and text[-1] != " ":
                    reach(text + " ", NEVER, before + likelihood, worth + value(text), number)
        ranked = sorted(longer.items(), key=lambda one: -add(*one[1][:2]) - one[1][2])
        paths = dict(ranked[:PATHS])

    def final(item: tuple[str, tuple[float, float, float, int]]) -> float:
        text, (quiet, spoken, worth, _) = item
        unfinished = value(text) if text and text[-1] != " " else 0.0
        return add(quiet, spoken) + worth + unfinished

    return max(paths.items(), key=final)[0].strip()


def alike(word: str) -> set[str]:
    """What this word would be if one sound had been taken for another, dropped or added."""
    found = set()
    for heard, said in SWAPS:
        at = word.find(heard)
        while at >= 0:
            found.add(word[:at] + said + word[at + len(heard) :])
            at = word.find(heard, at + 1)
    for at, letter in enumerate(word):
        before, after = word[:at], word[at:]
        if letter in VOWELS:
            found.update(before + weak + after for weak in WEAK)
            found.add(before + letter + after)
        if letter in WEAK or before.endswith(letter):
            found.add(before + after[1:])
    return found - {word}


def mend(text: str, words: WordList | WithSheng) -> str:
    """Replaces words that do not exist by a real word that sounds nearly the same.

    Names and other words that are like no real word stay as they were heard.
    """

    def mended(word: str) -> str:
        if len(word) < SHORTEST or simple(word) in words or words.is_verb(word):
            return word
        # In a fixed order, so that the same sound always gives the same word.
        near = sorted(alike(word))
        best = max(near, key=words.count, default=word)
        if words.count(best) >= USED:
            return best
        verbs = [other for other in near if words.is_verb(other)]
        return verbs[0] if len(verbs) == 1 else word

    return " ".join(mended(word) for word in text.split())
