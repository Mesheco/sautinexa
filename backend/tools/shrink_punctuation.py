"""Makes the punctuation model small enough to come with SautiNexa: 233 MB becomes about 30 MB.

    python tools/shrink_punctuation.py punct_cap_seg_47lang.onnx \\
        spe_unigram_64k_lowercase_47lang.model

Both files are from https://huggingface.co/1-800-BAD-CODE/punct_cap_seg_47_language (Apache 2.0).
It keeps only the pieces of words that Kiswahili uses, only the answer about marks after a word, and
smaller numbers. Needs onnx and sentencepiece, which SautiNexa itself does not use.
"""

import sys
import tempfile
from pathlib import Path

import numpy as np
import onnx
from onnx import numpy_helper
from onnx.utils import Extractor
from onnxruntime.quantization import quantize_dynamic
from sentencepiece import SentencePieceProcessor

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from app.speech.marks import FOLDER, MODEL, PIECES  # noqa: E402
from app.speech.spelling import WORDS  # noqa: E402


def main() -> None:
    pieces = SentencePieceProcessor(model_file=sys.argv[2])
    with np.load(WORDS) as data:
        words = data["words"].tobytes().decode("utf-8").split("\n")
    needed = {pieces.unk_id(), pieces.bos_id(), pieces.eos_id()}
    needed.update(pieces.piece_to_id(prefix + letter) for prefix in ("", "▁") for letter in
                  "abcdefghijklmnopqrstuvwxyz'-0123456789")  # fmt: skip
    needed.add(pieces.piece_to_id("▁"))
    for word in filter(None, words):
        needed.update(pieces.encode(word))
    kept = sorted(needed)

    model = onnx.load(sys.argv[1])
    model = Extractor(model).extract_model(["input_ids"], ["post_preds"])
    [table] = [one for one in model.graph.initializer if one.dims and one.dims[0] == len(pieces)]
    table.CopyFrom(numpy_helper.from_array(numpy_helper.to_array(table)[kept], table.name))
    FOLDER.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        whole = Path(folder) / "whole.onnx"
        onnx.save(model, whole)
        quantize_dynamic(whole, MODEL, op_types_to_quantize=["MatMul", "Gather", "Gemm"])
    lines = [f"{pieces.id_to_piece(one)}\t{pieces.get_score(one):.4f}" for one in kept]
    PIECES.write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(kept)} pieces, {MODEL.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
