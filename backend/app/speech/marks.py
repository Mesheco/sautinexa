"""Runs a small model that says where commas, full stops and question marks belong in Kiswahili.

The model is punct_cap_seg_47_language by 1-800-BAD-CODE (Apache 2.0), made smaller by
tools/shrink_punctuation.py.
"""

from functools import lru_cache
from pathlib import Path

import numpy as np

FOLDER = Path(__file__).with_name("punctuation")
MODEL, PIECES = FOLDER / "kiswahili.onnx", FOLDER / "pieces.txt"
START, END, UNKNOWN = "<s>", "</s>", "<unk>"
ANSWERS = {1: ".", 2: ",", 3: "?"}  # the model's other answers are for other alphabets
MOST_PIECES = 126  # the model reads 128, with the start and the end
WORDS_AT_ONCE, OVERLAP = 40, 10
WORST = -1e9


class MarksModel:
    def __init__(self) -> None:
        import onnxruntime  # loaded only when needed, like the speech library

        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 1
        self._session = onnxruntime.InferenceSession(
            str(MODEL), options, providers=["CPUExecutionProvider"]
        )
        lines = PIECES.read_text(encoding="utf-8").split("\n")
        table = [line.split("\t") for line in lines]
        self._scores = {
            piece: (number, float(score)) for number, (piece, score) in enumerate(table)
        }
        self._longest = max(map(len, self._scores))
        self._cut = lru_cache(20_000)(self._pieces)

    def _pieces(self, word: str) -> list[int]:
        """Cuts a word into the pieces that are most common together."""
        text = f"▁{word}"
        unknown = self._scores[UNKNOWN][0]
        best: list[tuple[float, list[int]]] = [(0.0, [])]
        for end in range(1, len(text) + 1):
            ways = [(best[end - 1][0] - 100, [*best[end - 1][1], unknown])]
            for start in range(max(0, end - self._longest), end):
                if known := self._scores.get(text[start:end]):
                    ways.append((best[start][0] + known[1], [*best[start][1], known[0]]))
            best.append(max(ways, key=lambda way: way[0]))
        return best[-1][1]

    def marks(self, words: list[str]) -> list[str]:
        """The mark after each word, or an empty text. The words are in small letters."""
        found: list[str] = []
        start = 0
        while True:
            part = self._part(words[start : start + WORDS_AT_ONCE])
            if start + WORDS_AT_ONCE >= len(words):
                return (
                    found[: start + (OVERLAP // 2 if start else 0)]
                    + part[OVERLAP // 2 if start else 0 :]
                )
            found = (
                found[: start + (OVERLAP // 2 if start else 0)]
                + part[OVERLAP // 2 if start else 0 :]
            )
            start += WORDS_AT_ONCE - OVERLAP

    def _part(self, words: list[str]) -> list[str]:
        pieces = [self._scores[START][0]]
        last = []  # where the last piece of each word is
        for word in words:
            pieces += self._cut(word)
            last.append(len(pieces) - 1)
        pieces = [*pieces[: MOST_PIECES + 1], self._scores[END][0]]
        [answers] = self._session.run(None, {"input_ids": np.array([pieces], dtype=np.int64)})
        return [ANSWERS.get(int(answers[0][at]), "") if at <= MOST_PIECES else "" for at in last]
