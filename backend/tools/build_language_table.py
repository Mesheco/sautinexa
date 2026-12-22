"""Rebuilds app/speech/letter_patterns.json. SautiNexa itself never runs this.

    python tools/build_language_table.py path/to/en/train.tsv path/to/sw/train.tsv

The two files are the training transcripts of FLEURS (en_us and sw_ke), by Google, under the
CC BY 4.0 licence: https://storage.googleapis.com/xtreme_translations/FLEURS102/en_us.tar.gz
The table holds only counts of letter patterns, not sentences.
"""

import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path

LETTERS = 28  # a to z, and the start and end of a word
TARGET = Path(__file__).parent.parent / "app/speech/letter_patterns.json"

# News sentences hardly mention church, so these words are added to each language. They are also
# kept whole in the table, marked with "=", because they matter most here.
CHURCH_WORDS = {
    "en": """church pastor bishop reverend sermon preach scripture bible verse verses chapter gospel
        jesus christ lord god holy spirit father son grace mercy faith hope love prayer pray praise
        worship blessed blessing salvation sin sins forgive forgiveness heaven angel prophet
        disciples apostle cross resurrection offering tithe fellowship congregation brothers
        sisters shall unto thou genesis exodus leviticus numbers deuteronomy joshua judges ruth
        samuel kings chronicles job psalm psalms proverbs ecclesiastes isaiah jeremiah ezekiel
        daniel matthew mark luke john acts romans corinthians galatians ephesians philippians
        colossians thessalonians timothy titus hebrews james peter jude revelation""",
    "sw": """kanisa mchungaji askofu mhubiri mahubiri hubiri maandiko biblia mstari mistari sura
        injili yesu kristo bwana mungu roho mtakatifu baba mwana neema rehema imani tumaini upendo
        maombi omba tuombe sifa asifiwe msifuni ibada kuabudu heri baraka barikiwa mbarikiwe wokovu
        dhambi samehe msamaha mbinguni malaika nabii wanafunzi mtume msalaba ufufuo sadaka zaka
        ushirika washirika ndugu dada wapendwa mwanzo kutoka walawi hesabu kumbukumbu torati yoshua
        waamuzi samweli wafalme nyakati ayubu zaburi mithali mhubiri isaya yeremia ezekieli danieli
        mathayo marko luka yohana matendo warumi wakorintho wagalatia waefeso wafilipi wakolosai
        wathesalonike timotheo tito waebrania yakobo petro yuda ufunuo karibuni haleluya amina""",
}


def count(path: str, language: str) -> dict[str, Counter]:
    """Counts each letter together with the zero, one or two letters before it."""
    with open(path, encoding="utf-8") as file:
        sentences = [row[3] for row in csv.reader(file, delimiter="\t", quoting=csv.QUOTE_NONE)]
    words = " ".join(sentences).lower().replace("'", "").split() + CHURCH_WORDS[language].split()
    patterns, before = Counter(), Counter()
    for word in words:
        if not (word.isascii() and word.isalpha()):
            continue
        marked = f"^^{word}$"
        for end in range(3, len(marked) + 1):
            for size in (1, 2, 3):
                pattern = marked[end - size : end]
                patterns[pattern] += 1
                before[pattern[:-1]] += 1
    return {"patterns": patterns, "before": before}


def chance(counts: dict[str, Counter], pattern: str) -> float:
    """How likely the last letter is after the others, leaning on shorter patterns when rare."""
    result = 1 / LETTERS
    for size in range(1, len(pattern) + 1):
        part = pattern[-size:]
        result = (counts["patterns"][part] + 4 * result) / (counts["before"][part[:-1]] + 4)
    return result


def main() -> None:
    english, kiswahili = count(sys.argv[1], "en"), count(sys.argv[2], "sw")
    patterns = sorted(set(english["patterns"]) | set(kiswahili["patterns"]))
    table = {p: round(math.log(chance(kiswahili, p) / chance(english, p)), 2) for p in patterns}
    for language, score in (("en", -6), ("sw", 6)):
        table |= {f"={word}": score for word in CHURCH_WORDS[language].split()}
    TARGET.write_text(json.dumps(table, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Wrote {len(table)} letter patterns to {TARGET}")


if __name__ == "__main__":
    main()
