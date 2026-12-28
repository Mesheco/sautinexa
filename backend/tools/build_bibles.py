"""Makes the Bible files in app/scripture/bibles from the downloads on eBible.org.

You do not need this to use SautiNexa. To run it again, download the files into one folder.
It makes only the Bibles that it finds there.
Each is at https://ebible.org/Scriptures/NAME_vpl.zip, with the names in SOURCES below. Then:

    python tools/build_bibles.py THE_FOLDER

The words are never changed. In the older Bibles it leaves out paragraph signs, Darby's stars, and
the square brackets around words that the translators added.
"""

import re
import sys
import zipfile
from pathlib import Path

TARGET = Path(__file__).resolve().parent.parent / "app" / "scripture" / "bibles"
SOURCES = {
    "kjv.tsv": "eng-kjv2006",
    "bsb.tsv": "engbsb",
    "web.tsv": "engwebp",
    "asv.tsv": "eng-asv",
    "ylt.tsv": "engylt",
    "dby.tsv": "engDBY",
    "rv.tsv": "eng-rv",
    "wbs.tsv": "engwebster",
    "fbv.tsv": "engfbv",
    "neno.tsv": "swhonen",
}
ADDED_WORDS_IN_BRACKETS = (
    "eng-kjv2006",
    "eng-asv",
    "engylt",
    "engDBY",
    "eng-rv",
    "engwebster",
)
BOOKS = (
    "GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SOL ISA "
    "JER LAM EZE DAN HOS JOE AMO OBA JON MIC NAH HAB ZEP HAG ZEC MAL MAT MAR LUK JOH ACT ROM 1CO "
    "2CO GAL EPH PHI COL 1TH 2TH 1TI 2TI TIT PHM HEB JAM 1PE 2PE 1JO 2JO 3JO JUD REV"
).split()
LINE = re.compile(r"(\w{3}) (\d+):(\d+) ?(.*)")


def convert(archive: Path, name: str) -> list[str]:
    with zipfile.ZipFile(archive) as files:
        lines = files.read(f"{name}_vpl.txt").decode("utf-8-sig").splitlines()
    rows, left_out = [], []
    for line in lines:
        book, chapter, verse, text = LINE.fullmatch(line).groups()
        if book not in BOOKS:
            continue  # the Apocrypha
        if name in ADDED_WORDS_IN_BRACKETS:
            text = re.sub(r"[¶*\[\]]", "", text).strip()
        if not text:
            left_out.append(f"{book} {chapter}:{verse}")
            continue
        rows.append(f"{BOOKS.index(book) + 1}\t{chapter}\t{verse}\t{text}")
    print(f"{name}: {len(rows)} verses. Empty in this translation: {', '.join(left_out) or 'none'}")
    return rows


def main() -> None:
    folder = Path(sys.argv[1])
    TARGET.mkdir(exist_ok=True)
    for file, name in SOURCES.items():
        if not (folder / f"{name}_vpl.zip").exists():
            continue
        rows = convert(folder / f"{name}_vpl.zip", name)
        (TARGET / file).write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
