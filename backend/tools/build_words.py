"""Counts Kiswahili words and pairs of words, for app/speech/spelling.py.

    python tools/build_words.py swahili-wikipedia.parquet

Needs pyarrow, which SautiNexa itself does not use. The text is the Kiswahili Wikipedia of
1 November 2023 (https://huggingface.co/datasets/wikimedia/wikipedia, folder 20231101.sw,
CC BY-SA) and the
Kiswahili Bible that comes with SautiNexa. Only counts are kept, never sentences.
"""

import random
import re
import sys
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pyarrow.parquet as parquet

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from app.scripture.books import BOOKS  # noqa: E402
from app.scripture.numbers import SWAHILI_TENS, SWAHILI_UNITS  # noqa: E402

BIBLE = BACKEND / "app/scripture/bibles/neno.tsv"
RESULT = BACKEND / "app/speech/kiswahili_words.npz"
PASSAGES = 60  # made for each way to name a book
BIBLE_COUNTS = 3  # sermons are closer to the Bible than to an encyclopedia
RARE_WORD, RARE_PAIR = 3, 2  # anything used less often is mostly spelling mistakes and names


def words_of(text: str) -> list[str]:
    return re.sub(r"[^\w\s]", " ", re.sub(r"['’‘]", "", text.lower())).split()


def bible() -> Iterator[list[str]]:
    for line in BIBLE.read_text(encoding="utf-8").splitlines():
        yield words_of(line.split("\t")[3])


def encyclopedia(file: str) -> Iterator[list[str]]:
    seen = set()
    for text in parquet.read_table(file, columns=["text"])["text"].to_pylist():
        for sentence in re.split(r"[.!?\n]+", text):
            words = [word for word in words_of(sentence) if word.isalpha()]
            if len(words) > 3 and tuple(words) not in seen:  # many pages share the same sentences
                seen.add(tuple(words))
                yield words


def number(value: int) -> str:
    units = ["", *SWAHILI_UNITS]
    tens = ["", *SWAHILI_TENS]
    return " na ".join(filter(None, (tens[value // 10], units[value % 10])))


def passages() -> Iterator[list[str]]:
    """The way preachers name a passage, which neither text above does. It makes no verse text."""
    chance = random.Random(1)
    for book in BOOKS:
        name = book.kiswahili.lower().lstrip("123 ")
        ways = [name, f"kitabu cha {name}"]
        if book.kiswahili[0].isdigit():
            count = ("kwanza", "pili", "tatu")[int(book.kiswahili[0]) - 1]
            ways = [f"{name} wa {count}", f"waraka wa {count} wa {name}", f"{count} {name}"]
        for way in ways:
            for _ in range(PASSAGES):
                chapter, verse, last = (number(chance.randint(1, 60)) for _ in range(3))
                yield f"katika {way} sura ya {chapter} mstari wa {verse}".split()
                yield f"kutoka {way} {chapter} mstari wa {verse} hadi wa {last}".split()
                yield f"tusome {way} mlango wa {chapter} mistari ya {verse}".split()


def main() -> None:
    words, pairs = Counter(), Counter()
    for source, times in (
        (bible(), BIBLE_COUNTS),
        (encyclopedia(sys.argv[1]), 1),
        (passages(), 1),
    ):
        for sentence in source:
            for before, word in zip(["", *sentence], sentence, strict=False):
                words[word] += times
                pairs[before, word] += times
            words[""] += times
    names = sorted(word for word, count in words.items() if count >= RARE_WORD)
    numbers = {word: number for number, word in enumerate(names)}
    kept = sorted(
        (numbers[a] * len(names) + numbers[b], count)
        for (a, b), count in pairs.items()
        if count >= RARE_PAIR and a in numbers and b in numbers
    )
    np.savez_compressed(
        RESULT,
        words=np.frombuffer("\n".join(names).encode("utf-8"), dtype=np.uint8),
        counts=np.array([words[name] for name in names], dtype=np.uint32),
        pair_steps=np.diff([pair for pair, _ in kept], prepend=0).astype(np.int64),
        pair_counts=np.array([count for _, count in kept], dtype=np.uint32),
        total=np.array(words.total()),
    )
    print(f"{len(names)} words, {len(kept)} pairs, {RESULT.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
