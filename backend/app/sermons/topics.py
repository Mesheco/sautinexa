"""Suggests topics by counting words. To teach SautiNexa a topic, add a row to the table.

This is counting, not understanding: a sermon can mention a word often and be about something else.
So the operator sees each suggestion and can remove it.
"""

import re
from collections import Counter

# English name | Kiswahili name | patterns for whole words, in small letters.
# Kiswahili changes the start of a word (kuomba, tuombe, anaomba), so some patterns begin with \w*.
TABLE = r"""
Faith | Imani | faith, believ\w+, believe, imani, \w*amini
Grace | Neema | grace, neema
Love | Upendo | lov(e|es|ed|ing), upendo, \w*penda
Prayer | Maombi | pray\w*, maombi, sala, \w*[uai]omb[ae]
Salvation | Wokovu | salvation, saved, savio(u)?r, wokovu, mwokozi, \w*okoka, \w*okolewa
Forgiveness | Msamaha | forgiv\w+, forgave, msamaha, \w*samehe\w*
Repentance | Toba | repent\w*, toba, \w*tubu
Holy Spirit | Roho Mtakatifu | holy spirit, holy ghost, roho mtakatifu
Hope | Tumaini | hope(s|d|ful)?, \w*tumaini\w*
Healing | Uponyaji | heal(s|ed|er|ing)?, uponyaji, \w*pony[ae]\w*
Thankfulness | Shukrani | thanksgiving, thankful\w*, grateful, gratitude, shukrani, \w*shukuru
Giving | Utoaji | tithe(s)?, offering(s)?, gener(ous|ously|osity), utoaji, zaka, sadaka
Family | Familia | famil(y|ies), marriage(s)?, husband(s)?, wife, wives, familia, ndoa, wazazi
Worship | Kuabudu | worship\w*, \w*abudu
Peace | Amani | peace, amani
Joy | Furaha | joy\w*, rejoic\w+, furaha, \w*furahi\w*
Fear | Hofu | fear(s|ed|ful)?, afraid, worr(y|ied|ies|ying), anxiety, hofu, wasiwasi, \w*ogop[ae]
Suffering | Mateso | suffer\w*, trial(s)?, tribulation(s)?, mateso, majaribu
Obedience | Utii | obey\w*, obedien\w+, disobedien\w+, \w*tii
Discipleship | Uanafunzi | disciple\w*, uanafunzi, wanafunzi
Mission | Uinjilisti | gospel, evangeli\w+, missionar\w+, injili, uinjilisti
Resurrection | Ufufuo | resurrection, risen, ufufuo, \w*fufuka
The cross | Msalaba | cross, crucif\w+, calvary, msalaba, \w*sulubi\w*
Serving | Huduma | serv(e|es|ed|ing|ant|ants), huduma, \w*tumikia
Kingdom of God | Ufalme wa Mungu | kingdom, ufalme
Wisdom | Hekima | wisdom, wise, hekima, busara
Sin | Dhambi | sin(s|ful|ned|ner|ners|ning)?, dhambi
Eternal life | Uzima wa milele | eternal life, everlasting life, heaven, uzima wa milele, mbinguni
"""

FEWEST_MENTIONS = 3
FEWEST_LINES = 2  # one excited sentence is not a topic
MOST = 5


def read_table() -> list[tuple[dict[str, str], re.Pattern[str]]]:
    topics = []
    for row in TABLE.strip().splitlines():
        english, kiswahili, patterns = (part.strip() for part in row.split(" | ", 2))
        words = "|".join(f"(?:{pattern.strip()})" for pattern in patterns.split(", "))
        topics.append(({"en": english, "sw": kiswahili}, re.compile(rf"\b(?:{words})\b")))
    return topics


TOPICS = read_table()


def suggest_topics(lines: list[tuple[str, str]]) -> list[str]:
    """The topics that (text, language) lines mention most, named in the main language."""
    if not lines:
        return []
    language = Counter(language for _, language in lines).most_common(1)[0][0]
    found = []
    for names, pattern in TOPICS:
        counts = [len(pattern.findall(text.lower())) for text, _ in lines]
        if sum(counts) >= FEWEST_MENTIONS and sum(map(bool, counts)) >= FEWEST_LINES:
            found.append((sum(counts), names[language]))
    found.sort(key=lambda pair: -pair[0])
    return [name for _, name in found[:MOST]]
