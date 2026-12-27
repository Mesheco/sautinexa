"""Chooses real Kiswahili words from the letters that the Kiswahili model thinks it heard.

The model writes each sound by itself, so "ikikua" can become "kikua". It is often unsure between
a few letters. This looks at all of them, and prefers those that make known words in a likely order.
A word that is not in the list can still be written, when the sound is clear enough.
"""

import math
from collections.abc import Sequence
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
        firsts = self._pairs // len(words)
        self._followers = np.bincount(firsts, minlength=len(words)).tolist()
        self._followed = np.bincount(firsts, self._pair_counts, minlength=len(words)).tolist()
        self.likelihood = lru_cache(100_000)(self._likelihood)

    def __contains__(self, word: str) -> bool:
        return word in self._numbers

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


def spell(moments: list[Moment], letters: Sequence[str], words: WordList) -> str:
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
