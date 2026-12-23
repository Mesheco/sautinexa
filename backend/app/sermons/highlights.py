"""Chooses sentences that stand for the whole sermon. It never writes a new one.

A sentence scores well when it uses the words that the sermon keeps coming back to. This is
arithmetic, not AI, so it needs no internet and cannot put words in the preacher's mouth. It can
still choose badly, so the operator decides what stays.
"""

import math
import re
from collections import Counter
from collections.abc import Callable

import numpy as np

from app.scripture.books import spell

MOST = 5
FEWEST_WORDS, MOST_WORDS = 6, 45
MOST_LETTERS = 500  # what the record accepts
FEWEST_MEANINGFUL = 4
FEWEST_SENTENCES = 2  # one sentence has nothing to be compared with
SENTENCES_FOR_EACH = 3  # a short talk gets fewer points
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
# How much a sentence loses for saying what an earlier point already says.
REPEATS = 0.6

# Words that say nothing about the subject.
EVERYDAY = frozenset(
    """
a about after again all also am an and any are as at be because been before being but by can come
could did do does doing done don down each even every few for from get go going got had has have
having he her here him his how i if in into is it its just know let like look made make many may me
more most much must my no not now of off on one only or other our out over own really right said
same say see she should so some such than that the their them then there these they thing things
this those through to today too two unto up us very want was way we well were what when where which
while who whom why will with would yes you your yours amen hallelujah
ni na ya wa za la cha vya kwa katika hii huyu hiyo hizo hizi hao hawa yule wale kama kwamba lakini
au pia sasa leo hapa hapo kule sana tu bado kila yote wote zote mimi wewe yeye sisi ninyi nyinyi wao
yangu yako yake yetu yenu wangu wako wake wetu wenu si hakuna kuna ndiyo ndio hapana basi kisha tena
kabla baada ili ambao ambaye ambayo ambapo alikuwa ilikuwa walikuwa kuwa ana una nina tuna wana mna
iko yuko niko tuko je nini nani gani wapi lini kitu mambo jambo moja amina haleluya bwana asifiwe
""".split()
)


def pieces(text: str) -> Counter[str]:
    """Four-letter pieces of the meaningful words. They bring together forms of one word, such as
    believe and believing, or upendo and wapendwa."""
    found: Counter[str] = Counter()
    for word in spell(text).split():
        if len(word) > 2 and word not in EVERYDAY:
            found.update(word[i : i + 4] for i in range(max(1, len(word) - 3)))
    return found


def sentences(lines: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """English lines are divided at full stops. Kiswahili lines have none, so they stay whole."""
    return [
        (part.strip(), language)
        for text, language in lines
        for part in SENTENCE_END.split(text)
        if part.strip()
    ]


def usable(sentence: str) -> bool:
    words = spell(sentence).split()
    meaningful = {word for word in words if len(word) > 2 and word not in EVERYDAY}
    return (
        FEWEST_WORDS <= len(words) <= MOST_WORDS
        and len(sentence) <= MOST_LETTERS
        and len(meaningful) >= FEWEST_MEANINGFUL
        and not sentence.endswith("?")
    )


def choose_highlights(
    lines: list[tuple[str, str]], is_scripture: Callable[[str, str], bool]
) -> list[str]:
    """Up to five sentences from (text, language) lines, in the order they were spoken.

    Quoted scripture is left out. The record shows it separately, with its exact words.
    """
    candidates = [
        text
        for text, language in sentences(lines)
        if usable(text) and not is_scripture(text, language)
    ]
    candidates = list(dict.fromkeys(candidates))
    if len(candidates) < FEWEST_SENTENCES:
        return []
    wanted = min(MOST, math.ceil(len(candidates) / SENTENCES_FOR_EACH))

    counted = [pieces(text) for text in candidates]
    seen_in = Counter(piece for counts in counted for piece in counts)
    column = {piece: number for number, piece in enumerate(seen_in)}
    table = np.zeros((len(candidates), len(column)), dtype=np.float32)
    for row, counts in enumerate(counted):
        for piece, count in counts.items():
            table[row, column[piece]] = count * np.log(1 + len(candidates) / seen_in[piece])
    table /= np.linalg.norm(table, axis=1, keepdims=True)
    centre = table.sum(axis=0)
    scores = table @ (centre / np.linalg.norm(centre))

    chosen: list[int] = []
    # Notices are unlike the rest of the sermon, so the less typical half is never chosen.
    scores[scores < np.median(scores)] = -np.inf
    left = scores.copy()
    for _ in range(wanted):
        best = int(np.argmax(left))
        chosen.append(best)
        left = np.minimum(left, scores - REPEATS * (table @ table[best]))
        left[chosen] = -np.inf
    return [candidates[number] for number in sorted(chosen)]
