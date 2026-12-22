"""Reads numbers that are written as words, in English and Kiswahili."""

from dataclasses import dataclass

ENGLISH_UNITS = {
    w: n for n, w in enumerate("one two three four five six seven eight nine".split(), 1)
}
TEENS = {
    w: n
    for n, w in enumerate(
        "ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(),
        10,
    )
}
ENGLISH_TENS = {
    w: n * 10
    for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)
}
SWAHILI_UNITS = {
    w: n for n, w in enumerate("moja mbili tatu nne tano sita saba nane tisa".split(), 1)
}
SWAHILI_TENS = {
    w: n * 10
    for n, w in enumerate(
        "kumi ishirini thelathini arobaini hamsini sitini sabini themanini tisini".split(), 1
    )
}
ORDINALS = {
    w: n
    for n, w in enumerate(
        "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth "
        "thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth".split(),
        1,
    )
} | {"kwanza": 1, "pili": 2}
ORDINAL_TENS = {w[:-1] + "ieth": n for w, n in ENGLISH_TENS.items()}

# Spellings that the speech models produce. "Na" (and) is sometimes joined to the word before.
MISSPELLED = {"fourty": "forty", "arubaini": "arobaini", "wili": "mbili", "ine": "nne"}
JOINED = {f"{word}na": word for word in SWAHILI_TENS}

SWAHILI_WORDS = [*SWAHILI_UNITS, *SWAHILI_TENS, *JOINED, "kwanza"]


@dataclass(frozen=True)
class Number:
    value: int
    end: int  # the position after its last word
    ordinal: bool = False
    exact: bool = True  # False when a word had to be guessed from a misspelling


def distance(first: str, second: str, limit: int) -> int:
    """How many letters must change to turn one word into the other. Stops counting at limit + 1."""
    if abs(len(first) - len(second)) > limit:
        return limit + 1
    row = list(range(len(second) + 1))
    for i, letter in enumerate(first, 1):
        previous, row[0] = row[0], i
        for j, other in enumerate(second, 1):
            change = previous + (letter != other)
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, change)
        if min(row) > limit:
            return limit + 1
    return row[-1]


def is_number_word(word: str) -> bool:
    return any(
        word in table
        for table in (
            ENGLISH_UNITS,
            TEENS,
            ENGLISH_TENS,
            SWAHILI_UNITS,
            SWAHILI_TENS,
            ORDINALS,
            ORDINAL_TENS,
        )
    )


def correct(word: str) -> str:
    """The Kiswahili number word that a misspelled word was probably meant to be."""
    if word in MISSPELLED:
        return MISSPELLED[word]
    if len(word) < 6 or is_number_word(word) or word in JOINED:
        return word
    near = [known for known in SWAHILI_WORDS if len(known) >= 6 and distance(word, known, 1) <= 1]
    return near[0] if len(near) == 1 else word


def read_number(words: list[str], start: int) -> Number | None:
    """The number that starts at this position, taking as many words as belong to it."""
    if start >= len(words):
        return None
    if words[start].rstrip("sthndr").isdigit():
        digits = words[start].rstrip("sthndr")
        return Number(int(digits), start + 1, digits != words[start])

    fixed = [correct(word) for word in words[start : start + 8]]
    exact = lambda end: fixed[:end] == words[start : start + end]  # noqa: E731
    found = english(fixed) or swahili(fixed)
    if not found:
        return None
    value, length, ordinal = found
    return Number(value, start + length, ordinal, exact(length))


def at(words: list[str], position: int) -> str:
    return words[position] if position < len(words) else ""


def english(words: list[str]) -> tuple[int, int, bool] | None:
    first, second = words[0], at(words, 1)
    if second == "hundred" and first in ("a", "one") or first == "hundred":
        length = 2 if second == "hundred" else 1
        skip = length + (at(words, length) == "and")
        rest = english(words[skip:]) if at(words, skip) else None
        if rest and rest[0] < 100:
            return 100 + rest[0], skip + rest[1], rest[2]
        return 100, length, False
    if first in ENGLISH_TENS:
        if second in ENGLISH_UNITS:
            return ENGLISH_TENS[first] + ENGLISH_UNITS[second], 2, False
        if second in ORDINALS and ORDINALS[second] < 10 and second not in ("kwanza", "pili"):
            return ENGLISH_TENS[first] + ORDINALS[second], 2, True
        return ENGLISH_TENS[first], 1, False
    if first in ENGLISH_UNITS and second in ("oh", "o", "zero") and at(words, 2) in ENGLISH_UNITS:
        return ENGLISH_UNITS[first] * 100 + ENGLISH_UNITS[words[2]], 3, False
    for table, ordinal in (
        (ENGLISH_UNITS, False),
        (TEENS, False),
        (ORDINALS, True),
        (ORDINAL_TENS, True),
    ):
        if first in table:
            return table[first], 1, ordinal
    return None


def swahili(words: list[str]) -> tuple[int, int, bool] | None:
    first, second = words[0], at(words, 1)
    if first == "mia":
        length, value = 1, 100
        if second in SWAHILI_UNITS:
            length, value = 2, 100 * SWAHILI_UNITS[second]
        skip = length + (at(words, length) == "na")
        rest = swahili(words[skip:]) if at(words, skip) else None
        if rest and rest[0] < 100:
            return value + rest[0], skip + rest[1], False
        return value, length, False
    if first in JOINED:
        tens = SWAHILI_TENS[JOINED[first]]
        if second in SWAHILI_UNITS:
            return tens + SWAHILI_UNITS[second], 2, False
        return tens, 1, False
    if first in SWAHILI_TENS:
        if second == "na" and at(words, 2) in SWAHILI_UNITS:
            return SWAHILI_TENS[first] + SWAHILI_UNITS[words[2]], 3, False
        return SWAHILI_TENS[first], 1, False
    return (SWAHILI_UNITS[first], 1, False) if first in SWAHILI_UNITS else None
