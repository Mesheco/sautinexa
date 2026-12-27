"""Learns where Kiswahili writers put full stops and capitals, for app/speech/writing.py.

    python tools/build_punctuation.py swahili-wikipedia.parquet

Needs pyarrow and scikit-learn, which SautiNexa itself does not use. It reads the same two texts as
build_words.py. Only weights of words and pairs of words are kept, never sentences.
"""

import re
import sys
import zlib
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pyarrow.parquet as parquet
from scipy.sparse import csr_matrix
from sklearn.linear_model import SGDClassifier

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from app.speech.writing import STOPS, WEIGHTS, Writer, clues  # noqa: E402

BIBLE = BACKEND / "app/scripture/bibles/neno.tsv"
TOKEN = re.compile(r"[^\W\d_]+(?:['’‘-][^\W\d_]+)*|[.,;:?!]|\n|\S")
GAPS = {",": 1, ";": 1, ":": 1, ".": 2, "?": 2, "!": 2}
OFTEN = {1: 8, 2: 6}  # how often a clue of one or two words must be seen
BIBLE_COPIES = 3
SMALL = 0.12  # a weaker clue is left out

Text = tuple[list[str], list[int]]  # words as they are written, and the mark after each


def read(text: str) -> Text | None:
    """None when the text has numbers or signs, because its marks can then mean something else."""
    words, marks = [], []
    for token in TOKEN.findall(re.sub(r"[“”\"«»()]", " ", text)):
        if token[0].isalpha():
            words.append(token.replace("’", "'").replace("‘", "'"))
            marks.append(0)
        elif not words:
            continue
        elif token in GAPS:
            marks[-1] = max(marks[-1], GAPS[token])
        elif token != "\n":
            return None
    return (words, marks) if len(words) > 5 and marks[-1] == 2 else None


def texts(file: str) -> tuple[list[Text], list[Text]]:
    """For learning, and for checking."""
    learn, check, seen = [], [], set()
    chapters = defaultdict(list)
    for line in BIBLE.read_text(encoding="utf-8").splitlines():
        book, chapter, _, text = line.split("\t")
        chapters[book, chapter].append(text)
    for place, verses in chapters.items():
        if found := read(" ".join(verses)):
            if zlib.crc32(repr(place).encode()) % 20 == 0:
                check.append(found)
            else:
                learn += [found] * BIBLE_COPIES
    for page in parquet.read_table(file, columns=["text"])["text"].to_pylist():
        for paragraph in page.split("\n"):
            if len(paragraph) < 60 or paragraph in seen:
                continue
            seen.add(paragraph)
            if found := read(paragraph):
                (check if zlib.crc32(paragraph.encode()) % 50 == 0 else learn).append(found)
    return learn, check


def gaps(all_texts: Iterable[Text]):
    for words, marks in all_texts:
        plain = [word.lower() for word in words]
        since = 0
        for at in range(len(words) - 1):  # the last mark is always there, so it teaches nothing
            since += 1
            yield clues(plain, at, since), marks[at]
            if marks[at] == 2:
                since = 0


def capitals(all_texts: Iterable[Text]) -> dict[str, str]:
    """How to write words, and pairs of words, that usually have a capital."""
    ways, pairs = defaultdict(Counter), defaultdict(Counter)
    for words, marks in all_texts:
        for at in range(1, len(words)):
            if marks[at - 1] != 2:  # every word has a capital at the start of a sentence
                word = words[at]
                ways[word.lower()][word] += 1
                if at + 1 < len(words):
                    pairs[f"{word} {words[at + 1]}".lower()][word] += 1
    written = {}
    for table, least in ((ways, 4), (pairs, 6)):
        for key, seen in table.items():
            best, count = seen.most_common(1)[0]
            usual = written.get(key.split(" ")[0], key.split(" ")[0])
            if seen.total() >= least and count > 0.6 * seen.total() and best != usual:
                written[key] = best
    return written


def main() -> None:
    learn, check = texts(sys.argv[1])
    counts = Counter(clue for found, _ in gaps(learn) for clue in found)
    kept = [clue for clue, n in counts.items() if n >= OFTEN[clue.count(" ") or 1]]
    number = {clue: at for at, clue in enumerate(kept)}
    columns, ends, answers = [], [0], []
    for found, mark in gaps(learn):
        columns += [number[clue] for clue in found if clue in number]
        ends.append(len(columns))
        answers.append(mark)
    table = csr_matrix(
        (np.ones(len(columns), np.float32), columns, ends), (len(answers), len(kept))
    )
    print(f"{len(answers)} gaps, {len(kept)} clues", flush=True)
    model = SGDClassifier(
        loss="log_loss", alpha=3e-7, max_iter=6, tol=None, n_jobs=3, random_state=1
    )
    model.fit(table, np.array(answers))
    weights = model.coef_[2] - model.coef_[0]  # a full stop, compared with no mark at all
    strong = np.flatnonzero(np.abs(weights) > SMALL)
    names = capitals(learn)
    np.savez_compressed(
        WEIGHTS,
        clues=np.frombuffer("\n".join(kept[at] for at in strong).encode(), dtype=np.uint8),
        weights=np.round(weights[strong] * 100).clip(-32000, 32000).astype(np.int16),
        start=np.array(model.intercept_[2] - model.intercept_[0]),
        capitals=np.frombuffer(
            "\n".join(f"{key}\t{way}" for key, way in names.items()).encode(), dtype=np.uint8
        ),
    )
    print(f"{len(strong)} clues, {len(names)} capitals, {WEIGHTS.stat().st_size / 1e6:.1f} MB")

    writer = Writer()
    for name, group in (("comma", (",",)), ("full stop", STOPS)):
        number = 1 if group == (",",) else 2
        right = guessed = there = 0
        for words, marks in check[:1500]:
            found = writer.marks([word.lower() for word in words])[:-1]
            right += sum(a in group and b == number for a, b in zip(found, marks, strict=False))
            guessed += sum(a in group for a in found)
            there += marks[:-1].count(number)
        print(
            f"{name}: {right / guessed:.0%} of those written are right, {right / there:.0%} found"
        )


if __name__ == "__main__":
    main()
