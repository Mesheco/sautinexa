"""The 66 books of the Bible, and the names that people use for them.

Books are numbered 1 (Genesis) to 66 (Revelation). To teach SautiNexa another name for a book,
add it to the lists here, in small letters.
"""

import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class Book:
    number: int
    english: str
    kiswahili: str
    names: tuple[str, ...]  # other names in either language, in small letters
    # True for a name that is also an everyday word or a person, such as Mark or Hesabu.
    everyday: bool

    def name(self, language: str) -> str:
        return self.kiswahili if language == "sw" else self.english


# English | Kiswahili | other names. A star marks everyday words.
# Books that come in twos and threes are written once here, with the count in front.
TABLE = """
Genesis | *Mwanzo |
Exodus | *Kutoka |
Leviticus | Walawi | mambo ya walawi
*Numbers | *Hesabu |
Deuteronomy | *Kumbukumbu la Torati | torati, kumbukumbu, kumbukumbu ya torati, kumbukumbu na torati
Joshua | Yoshua | *
Judges | Waamuzi | *
Ruth | Ruthu | *, ruth
2 Samuel | Samweli | *, samueli
2 Kings | Wafalme | *, king
2 Chronicles | Mambo ya Nyakati | *nyakati, chronicle
Ezra | Ezra | *
Nehemiah | Nehemia |
Esther | Esta | *, ester
Job | Ayubu | *
Psalms | Zaburi | psalm, salm, salms, palms, sabuli, saburi
Proverbs | Mithali | methali, proverb
Ecclesiastes | Mhubiri | *
Song of Solomon | Wimbo Ulio Bora | song of songs, songs of solomon, wimbo wa sulemani, wimbo bora
Isaiah | Isaya |
Jeremiah | Yeremia |
Lamentations | Maombolezo | lamentation
Ezekiel | Ezekieli |
Daniel | Danieli | *
Hosea | Hosea |
Joel | Yoeli | *
Amos | Amosi | *
Obadiah | Obadia |
Jonah | Yona | *
Micah | Mika | *
Nahum | Nahumu |
Habakkuk | Habakuki | habakuk, habakkuki
Zephaniah | Sefania |
Haggai | Hagai |
Zechariah | Zekaria | zachariah
Malachi | Malaki |
Matthew | Mathayo | *, mathew, matayo, matthews
Mark | Marko | *
Luke | Luka | *
John | Yohana | *
Acts | Matendo | *, acts of the apostles, matendo ya mitume
Romans | Warumi | roman, romance
2 Corinthians | Wakorintho | corinthian, wakorinto, korintho
Galatians | Wagalatia | galatian
Ephesians | Waefeso | ephesian, efeso
Philippians | Wafilipi | philippian, philippines, filipians
Colossians | Wakolosai | colossian, wakolosayi
2 Thessalonians | Wathesalonike | thessalonian, wathesaloniki, wathesalonika
2 Timothy | Timotheo | *
Titus | Tito | *
Philemon | Filemoni |
Hebrews | Waebrania | hebrew
James | Yakobo | *
2 Peter | Petro | *
3 John | Yohana | *
Jude | Yuda | *
Revelation | Ufunuo | *, revelations, ufunuo wa yohana, revelation of john
"""


def spell(name: str) -> str:
    """Small letters without accents or apostrophes, so that spellings are easy to compare."""
    letters = unicodedata.normalize("NFKD", name.lower())
    return re.sub(r"[^a-z0-9 ]", "", letters)


def read_table() -> tuple[tuple[Book, ...], dict[tuple[str, ...], tuple[int, ...]], frozenset[str]]:
    """Returns the books, which books each name can mean, and the everyday names."""
    books: list[Book] = []
    meanings: dict[tuple[str, ...], tuple[int, ...]] = {}
    everyday_names: set[str] = set()
    for row in TABLE.strip().splitlines():
        english, kiswahili, others = (part.strip() for part in row.split("|"))
        count = int(english[0]) if english[0].isdigit() else 0
        english = english.lstrip("123 ")
        extra = [name.strip() for name in others.split(",") if name.strip()]
        everyday = [name for name in (english, kiswahili) if name.startswith("*") or "*" in extra]
        english, kiswahili = english.lstrip("*"), kiswahili.lstrip("*")
        everyday += [name for name in extra if name.startswith("*") and name != "*"]
        names = tuple(spell(n) for n in (english, kiswahili, *extra) if n != "*")
        numbers = []
        for part in range(1, count + 1) if count else (0,):
            numbers.append(len(books) + 1)
            prefix = f"{part} " if part else ""
            books.append(
                Book(numbers[-1], prefix + english, prefix + kiswahili, names, bool(everyday))
            )
        everyday_names.update(spell(name) for name in everyday)
        for name in names:
            # "John" is the gospel. "First John" is found by the number in front.
            meanings.setdefault(tuple(name.split()), tuple(numbers))
    return tuple(books), meanings, frozenset(everyday_names)


BOOKS, MEANINGS, EVERYDAY = read_table()

# "First", "second" and "third" books, from the name without its number.
NUMBERED: dict[str, tuple[int, ...]] = {}
for _book in BOOKS:
    if _book.english[0].isdigit():
        for _name in _book.names:
            NUMBERED[_name] = (*NUMBERED.get(_name, ()), _book.number)
