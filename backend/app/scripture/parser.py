"""Finds spoken Bible references, such as "Warumi nane, ishirini na nane", in a line of text.

This uses fixed rules and no AI model, so the same words always give the same answer. It never
returns a chapter or verse that does not exist. When the words can mean more than one passage, or
the rules had to guess, the result says so and lists the other possibilities.
"""

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, replace

from app.scripture.books import BOOKS, EVERYDAY, MEANINGS, NUMBERED
from app.scripture.numbers import (
    MISSPELLED,
    SWAHILI_TENS,
    SWAHILI_UNITS,
    Number,
    correct,
    distance,
    is_number_word,
    read_number,
)

# The last verse of every chapter that exists: {(book, chapter): verse}
Verses = Mapping[tuple[int, int], int]

PSALMS = 19

CHAPTER_WORDS = frozenset("chapter chapters chap ch sura surah mlango".split())
VERSE_WORDS = frozenset(
    "verse verses vs v mstari mistari msitari mustari mstali mistali aya".split()
)
TO_WORDS = frozenset("to through thru until till hadi mpaka -".split())
AND_WORDS = frozenset("and na &".split())
# Words that may stand between the parts of a reference.
FILLERS = frozenset(
    "the of from in at starting beginning reading read number na ya wa la cha za kwa kuanzia "
    "kutoka katika kwenye namba tunasoma tusome inasema".split()
)
# Words that show that a Bible book is meant, and not a person or an everyday word.
CUES = frozenset(
    "book kitabu bible biblia scripture scriptures gospel injili epistle letter waraka turn open "
    "read reading fungua tufungue fungueni soma tusome somo tunasoma chapter sura".split()
)
# Real words that are one letter away from the name of a book.
NOT_BOOKS = frozenset(("number", "judge", "action", "wanaume", "ufufuo"))
COUNTS = {"first": 1, "1st": 1, "1": 1, "one": 1, "i": 1, "kwanza": 1, "moja": 1,
          "second": 2, "2nd": 2, "2": 2, "two": 2, "ii": 2, "pili": 2, "mbili": 2,
          "third": 3, "3rd": 3, "3": 3, "three": 3, "iii": 3, "tatu": 3}  # fmt: skip
# "The first letter of Paul to the Corinthians"
AFTER_COUNT = frozenset(
    "book letter epistle of paul the to ya wa cha la kwa waraka kitabu paulo - .".split()
)
KISWAHILI_COUNTS = {"kwanza": 1, "pili": 2, "tatu": 3}
LONGEST_NAME = max(len(name) for name in MEANINGS)

TOKEN = re.compile(
    r"\d{1,3}(?:,\d{3})+|\d+(?:st|nd|rd|th)?\b|[^\W\d_]+(?:'[^\W\d_]+)*|[-–—:;,.?!&]"
)


@dataclass(frozen=True, order=True)
class Reference:
    """A passage. Without verses it means the whole chapter."""

    book: int
    chapter: int
    first: int | None = None
    last: int | None = None  # empty for a single verse

    def label(self, language: str = "en") -> str:
        name = BOOKS[self.book - 1].name(language)
        text = f"{'Psalm' if name == 'Psalms' else name} {self.chapter}"
        if self.first:
            text += f":{self.first}"
        if self.last:
            text += f"-{self.last}"
        return text


@dataclass(frozen=True)
class Mention:
    """A reference that was heard, and how it was understood."""

    reference: Reference
    heard: str
    certain: bool
    alternatives: tuple[Reference, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class Place:
    """Where the sermon is now, so that "verse 16" alone can be understood."""

    book: int
    chapter: int | None = None


@dataclass(frozen=True)
class Token:
    text: str
    start: int
    end: int


@dataclass(frozen=True)
class Name:
    """The name of a book, found at some position."""

    books: tuple[int, ...]  # more than one when "first" or "second" was not heard
    start: int
    end: int
    exact: bool
    everyday: bool
    spelling: str = ""  # as it is written in the table of names


@dataclass
class Parts:
    """The numbers that belong to one reference."""

    chapter: int | None = None
    first: int | None = None
    last: int | None = None
    labelled: bool = False  # "chapter", "verse" or a colon was used
    loose: tuple[int, ...] = ()  # numbers with nothing between them, such as 3 16
    exact: bool = True
    digits: bool = False  # the chapter was written as 828, not in words
    note: str = ""
    end: int = 0

    @property
    def empty(self) -> bool:
        return self.chapter is None and self.first is None


def tokenise(text: str) -> list[Token]:
    # Accents are removed letter by letter, so positions still match the original text.
    plain = "".join(
        unicodedata.normalize("NFKD", letter)[0] if letter.isalpha() else letter for letter in text
    )
    plain = plain.replace("’", "'")
    tokens = []
    for match in TOKEN.finditer(plain.lower()):
        word = match.group()
        if word in ("–", "—"):
            word = "-"
        between = match.start() and plain[match.start() - 1 : match.end() + 1]
        if word == "." and between and re.fullmatch(r"\d\.\d", between):
            word = ":"  # "3.16" is another way to write 3:16
        if word == "-" and between and re.fullmatch(r"[^\W\d_].?[^\W\d_]", between):
            continue  # "twenty-eight"
        tokens.append(Token(word.replace("'", ""), match.start(), match.end()))
    return tokens


def join_tens(tokens: list[Token]) -> list[Token]:
    """Joins a number that the Kiswahili speech model wrote as two words, such as "aroba ini"."""
    joined: list[Token] = []
    for token in tokens:
        if joined and joined[-1].text not in SWAHILI_TENS:
            whole = joined[-1].text + token.text
            whole = MISSPELLED.get(whole, whole)
            if whole in SWAHILI_TENS and len(token.text) > 1 and token.text not in SWAHILI_UNITS:
                joined[-1] = Token(whole, joined[-1].start, token.end)
                continue
        joined.append(token)
    return joined


def separate(tokens: list[Token]) -> list[Token]:
    """Splits words that the Kiswahili speech model wrote as one, such as "yohanasura"."""
    separated: list[Token] = []
    joined = join_tens(tokens)
    for number, token in enumerate(joined):
        word = token.text
        before = separated[-1].text if separated else ""
        after = joined[number + 1].text if number + 1 < len(joined) else ""
        if len(word) == 6 and distance(word, "mstari", 1) == 1:
            token = replace(token, text="mstari")  # "mskari wa tatu"
        cut = 0
        if match := re.fullmatch(r"(\w{4,})su[rld]a", word):
            cut = len(match[1])  # "malakisula ya tatu"
        elif word in ("suraya", "wakwanza", "wapili", "yakwanza", "yapili"):
            cut = 4 if word == "suraya" else 2
        elif word.startswith("katika") and (word[6:],) in MEANINGS:
            cut = 6
        elif before in CHAPTER_WORDS | VERSE_WORDS and word[:2] in ("wa", "ya"):
            cut = 2 if word[2:] in SWAHILI_UNITS else 0  # "mstari wanne"
        elif correct(before) in SWAHILI_TENS and word.startswith("na"):
            cut = 2 if word[2:] in SWAHILI_UNITS else 0  # "ishirini nanane"
        if cut:
            middle = min(token.start + cut, token.end)
            separated.append(Token(word[:cut], token.start, middle))
            token = Token(word[cut:], middle, token.end)
        # "Suda ya kumi", "suu ya pili": a misheard "sura"
        if re.fullmatch(r"su\w{1,3}", token.text) and after == "ya":
            token = replace(token, text="sura")
        separated.append(token)
    return separated


class Reader:
    """Reads the references in one line."""

    def __init__(self, text: str, verses: Verses) -> None:
        self.text = text
        self.verses = verses
        self.tokens = separate(tokenise(text))
        self.words = [token.text for token in self.tokens]

    def word(self, position: int) -> str:
        return self.words[position] if 0 <= position < len(self.words) else ""

    # Names of books

    def name_at(self, start: int) -> Name | None:
        """The book named at this position, with its "first" or "second" in front or behind."""
        count = COUNTS.get(self.word(start))
        if count:
            after = start + 1
            while self.word(after) in AFTER_COUNT:
                after += 1
            name = self.plain_name(after)
            if name and (numbered := self.numbered(name, count)):
                return replace(numbered, start=start)
        name = self.plain_name(start)
        if not name:
            return None
        # "Wakorintho wa kwanza", "Petro wa pili"
        after = name.end + (self.word(name.end) in ("wa", "ya", "cha", "la"))
        count = KISWAHILI_COUNTS.get(self.word(after))
        if count and after > name.end:
            numbered = self.numbered(name, count)
            # "Yohana wa kwanza" may also mean its first chapter, so a number must follow.
            clear = len(name.books) > 1 or read_number(self.words, after + 1)
            follows = self.word(after + 1) in CHAPTER_WORDS or clear
            if numbered and follows:
                return replace(numbered, end=after + 1)
        # "Wakorintho 1 13:4"
        if len(name.books) > 1 and self.word(name.end) in ("1", "2", "moja", "mbili"):
            following = name.end + 1
            if self.word(following) in CHAPTER_WORDS or read_number(self.words, following):
                numbered = self.numbered(name, COUNTS[self.word(name.end)])
                if numbered:
                    return replace(numbered, end=following, exact=False)
        return name

    def numbered(self, name: Name, count: int) -> Name | None:
        """The first, second or third book with this name."""
        books = NUMBERED.get(name.spelling)
        if not books:
            return None
        wanted = [b for b in books if BOOKS[b - 1].english.startswith(str(count))]
        return replace(name, books=tuple(wanted), everyday=False) if wanted else None

    def plain_name(self, start: int) -> Name | None:
        for length in range(LONGEST_NAME, 0, -1):
            words = tuple(self.words[start : start + length])
            if len(words) == length and words in MEANINGS:
                return self.found(words, start, start + length, exact=True)
        joined = self.word(start) + self.word(start + 1)
        if self.word(start) == "wa" and (joined,) in MEANINGS:  # "wa filipi"
            return self.found((joined,), start, start + 2, exact=False)
        # The Kiswahili speech model sometimes doubles a vowel: "maarko".
        word = re.sub(r"([aeiou])\1+", r"\1", self.word(start))
        if word != self.word(start) and (word,) in MEANINGS:
            return self.found((word,), start, start + 1, exact=False)
        if len(word) < 5 or word in NOT_BOOKS or is_number_word(word) or word in CUES:
            return None
        # "Chapter" right after it shows that some book is meant, so allow a worse spelling.
        labelled = self.word(start + 1) in CHAPTER_WORDS
        meanings: dict[tuple[int, ...], tuple[str, ...]] = {}
        closest = 3
        for names, books in MEANINGS.items():
            if len(names) > 1 or len(names[0]) < 6:
                continue
            limit = 2 if labelled or min(len(names[0]), len(word)) >= 7 else 1
            apart = distance(word, names[0], limit)
            if apart > limit or apart > closest or (len(word) < 6 and not labelled):
                continue
            if apart < closest:
                closest, meanings = apart, {}
            meanings[books] = names
        if len(meanings) != 1:
            return None
        return self.found(next(iter(meanings.values())), start, start + 1, exact=False)

    def found(self, names: tuple[str, ...], start: int, end: int, exact: bool) -> Name:
        spelling = " ".join(names)
        return Name(MEANINGS[names], start, end, exact, spelling in EVERYDAY, spelling)

    def has_cue(self, start: int) -> bool:
        return any(word in CUES for word in self.words[max(0, start - 4) : start])

    # Numbers

    def parts_at(self, start: int, labels_only: bool = False, psalms: bool = False) -> Parts:
        """Reads chapter and verse numbers from this position until other words begin."""
        parts = Parts(end=start)
        position, fillers = start, 0
        label = link = ""
        loose: list[int] = []
        while position < len(self.words):
            word = self.word(position)
            number = read_number(self.words, position)
            if number and psalms and parts.empty and number.value == 1:
                # "Psalm one nineteen verse five" is Psalm 119:5.
                second = read_number(self.words, number.end)
                if second and 10 <= second.value <= 50 and self.word(second.end) in VERSE_WORDS:
                    number = replace(second, value=100 + second.value)
            if number:
                following = self.word(number.end)
                if number.ordinal and following in CHAPTER_WORDS | VERSE_WORDS and not label:
                    label = "chapter" if following in CHAPTER_WORDS else "verse"  # "third chapter"
                    number = replace(number, end=number.end + 1)
                english_filler = fillers and not label and self.word(position - 1) not in (
                    "ya", "wa", "la", "cha", "za",
                )  # fmt: skip
                if english_filler or (labels_only and parts.empty and not label):
                    break
                if not self.place(parts, number, label, link):
                    break
                if label or link == ":":
                    parts.labelled = True
                if not label and not link:
                    loose.append(number.value)
                elif loose and link != "to":
                    loose.append(-1)  # not loose any more
                parts.exact &= number.exact
                if parts.first is None:
                    parts.digits = word.isdigit() and not parts.labelled
                position = parts.end = number.end
                label, link, fillers = "", "", 0
                continue
            if word in CHAPTER_WORDS or (word in VERSE_WORDS):
                label = "chapter" if word in CHAPTER_WORDS else "verse"
            elif word == ":" and not parts.empty and parts.end == position:
                link = ":"
            elif word == "-" and parts.first is None and not parts.empty:
                link = "-"
            elif word in TO_WORDS and not parts.empty:
                link = "to"
            elif word in AND_WORDS and not parts.empty and parts.end == position:
                link = "na" if word == "na" else "and"
            elif word == "," and not link:
                link = ","
            elif word in (".", ";") and self.word(position + 1) in CHAPTER_WORDS | VERSE_WORDS:
                pass  # "John chapter 3. Verse 16."
            elif word in FILLERS and fillers < 3:
                fillers += 1
            else:
                break
            position += 1
        if loose and -1 not in loose:
            parts.loose = tuple(loose)
        return parts

    def place(self, parts: Parts, number: Number, label: str, link: str) -> bool:
        """Puts a number where it belongs. Returns False if it belongs to something else."""
        value = number.value
        if parts.first is None and parts.chapter is None:
            if label == "verse":
                parts.first = value
            else:
                parts.chapter = value
            return True
        if parts.first is None:
            if label == "chapter" or (link in ("to", "and") and label != "verse"):
                return False
            if link in ("na", "-") and not label:
                parts.note = "Check the verse."  # "7-14" is often how 7:14 is written
            parts.first = value
            return True
        if parts.chapter is None and label == "chapter":  # "verse 16 of chapter 3"
            parts.chapter = value
            return True
        latest = parts.last or parts.first
        if link == "to" and not parts.last and label != "chapter":
            if value > parts.first and self.word(number.end) != ":":
                parts.last = value
                return True
            parts.note = "The passage may continue into another chapter."
            return False
        if link in ("and", "na", ",") and value == latest + 1 and label != "chapter":
            parts.last = value
            return True
        return False

    # Whole references

    def exists(self, reference: Reference) -> bool:
        last_verse = self.verses.get((reference.book, reference.chapter))
        return (
            bool(last_verse)
            and (reference.last or reference.first or 1) <= last_verse
            and (reference.first is None or reference.first >= 1)
        )

    def one_chapter(self, book: int) -> bool:
        return (book, 1) in self.verses and (book, 2) not in self.verses

    def split_digits(self, book: int, digits: str, last: int | None) -> list[Reference]:
        """Speech models write "eight twenty-eight" as 828. Finds where it can be divided."""
        found = []
        for cut in range(1, len(digits)):
            chapter, verse = digits[:cut], digits[cut:]
            if verse[0] != "0":
                end = last if last and last > int(verse) else None
                found.append(Reference(book, int(chapter), int(verse), end))
        return [reference for reference in found if self.exists(reference)]

    def readings(self, book: int, parts: Parts) -> tuple[list[Reference], bool, str]:
        """Every passage that the numbers can mean, most likely first."""
        chapter, first, last = parts.chapter, parts.first, parts.last
        if self.one_chapter(book) and not (chapter == 1 and first):
            if first is None:
                chapter, first = 1, chapter  # "Jude 24" is verse 24
            elif chapter is None:
                chapter = 1
        if chapter is None:
            return [], False, ""
        direct = Reference(book, chapter, first, last)
        others: list[Reference] = []
        if book == PSALMS and len(parts.loose) >= 2 and parts.loose[0] == 1:
            # "Psalm one nineteen" is Psalm 119.
            second = parts.loose[1]
            if 10 <= second <= 50:
                verse = parts.loose[2] if len(parts.loose) > 2 else None
                others.append(Reference(book, 100 + second, verse))
        if first is None and (parts.digits or not self.exists(direct)):
            others += self.split_digits(book, str(chapter), None)
        others = [reference for reference in others if self.exists(reference)]
        if self.exists(direct):
            # Only a long number, such as Psalm 101, may hide a verse.
            return [direct, *(others if chapter > 99 else [])], True, ""
        if first is not None:
            joined = self.split_digits(book, f"{chapter}{first}", last)
            others += [reference for reference in joined if reference not in others]
        if others:
            return others, False, ""
        # Keep the part that exists, and say what was wrong.
        last_verse = self.verses.get((book, chapter))
        if not last_verse:
            return [], False, ""
        whole = Reference(book, chapter)
        note = f"{whole.label()} has only {last_verse} verses. Check the verse."
        if first and first <= last_verse:
            return [Reference(book, chapter, first)], False, note
        return [whole], False, note

    def mention(self, name: Name, parts: Parts, start: int, end: int) -> Mention | None:
        found: list[Reference] = []
        direct, note = True, ""
        for book in name.books:
            references, exact, problem = self.readings(book, parts)
            if references and problem and found:
                continue
            found += references
            direct &= exact
            note = note or problem
        if not found:
            return None
        if len(name.books) > 1:
            kind = " or ".join(BOOKS[book - 1].english for book in name.books)
            note = note or f"It could be {kind}."
        clear = parts.labelled or not name.everyday
        certain = name.exact and parts.exact and direct and clear and len(name.books) == 1
        note = note or parts.note
        alternatives = tuple(dict.fromkeys(r for r in found[1:] if r != found[0]))
        heard = self.text[self.tokens[start].start : self.tokens[end - 1].end]
        return Mention(found[0], heard, certain and not note, alternatives[:4], note)


def find_references(
    text: str, verses: Verses, place: Place | None = None
) -> tuple[list[Mention], Place | None]:
    """The references in a line, and where the sermon is after it.

    "Place" is where the sermon was before the line. It completes references such as "verse 16".
    """
    reader = Reader(text, verses)
    mentions: list[Mention] = []
    position = 0
    while position < len(reader.words):
        name = reader.name_at(position)
        if name:
            mention, place, position = after_a_name(reader, name, None, position, place)
            if mention:
                mentions.append(mention)
            continue

        word = reader.word(position)
        number = read_number(reader.words, position)
        labelled = word in CHAPTER_WORDS | VERSE_WORDS or (
            number and number.ordinal and reader.word(number.end) in CHAPTER_WORDS | VERSE_WORDS
        )
        if labelled or (number and number.ordinal):
            before = reader.parts_at(position, labels_only=True)
            # "The third chapter of John", "the twenty-third Psalm"
            following = before.end if not before.empty else (number.end if number else position)
            if before.empty and number and not labelled:
                before = Parts(chapter=number.value, labelled=True, end=number.end)
                psalm = reader.plain_name(following)
                if not psalm or psalm.books != (PSALMS,):
                    position += 1
                    continue
            if not before.empty:
                skipped = following
                while reader.word(skipped) in FILLERS | {"book", "kitabu", "gospel", "injili"}:
                    skipped += 1
                name = reader.name_at(skipped)
                if name:
                    mention, place, position = after_a_name(reader, name, before, position, place)
                    if mention:
                        mentions.append(mention)
                    continue
                mention, place = without_a_name(reader, before, position, place)
                if mention:
                    mentions.append(mention)
                position = following
                continue
            if place and word in CHAPTER_WORDS and reader.word(position + 1) == "ya":
                place = Place(place.book)  # "sura ya ..." with a number that was not understood
        position += 1
    return mentions, place


def after_a_name(
    reader: Reader, name: Name, before: Parts | None, start: int, place: Place | None
) -> tuple[Mention | None, Place | None, int]:
    parts = reader.parts_at(name.end, psalms=name.books == (PSALMS,))
    end = max(name.end, parts.end)
    if before:
        if parts.empty:
            parts, end = before, name.end
        elif parts.first is None and before.chapter is None:  # "verse 16 of John 3"
            parts.first, parts.last, parts.labelled = before.first, before.last, True
        elif parts.chapter is None and before.first is None:  # "chapter 3 of John, verse 16"
            parts.chapter, parts.labelled = before.chapter, True

    after = reader.word(name.end)
    if reader.word(name.start) == "kutoka" and not before and after[:1].isalpha():
        # "Tusome kutoka Petro sura ya pili": from a book, whose name was perhaps not understood.
        if after not in CHAPTER_WORDS | VERSE_WORDS and not read_number(reader.words, name.end):
            return None, place, name.end

    cue = reader.has_cue(name.start) or before is not None
    following = reader.word(end)
    last_word = not following or not following[0].isalnum()
    if parts.empty or (parts.chapter is None and not reader.one_chapter(name.books[0])):
        # Only the book was named. Remember it, in case the chapter comes in the next line.
        # "Katika sura hii" (in this chapter) resembles Kutoka, so a guessed name needs "ya".
        labelled = parts.empty and reader.word(name.end) in CHAPTER_WORDS
        if labelled and (name.exact or reader.word(name.end + 1) == "ya"):
            # "Isaya sura ya ..." and then a number that was not understood. The chapter from
            # before is not the one that is meant, so a verse that follows must not be put there.
            place = Place(name.books[0]) if name.exact and len(name.books) == 1 else None
        meant = name.exact and len(name.books) == 1 and (cue or (last_word and not name.everyday))
        same = place and place.book in name.books
        if meant and not same:
            place = Place(name.books[0])
        if parts.first is not None and place and place.book in name.books and place.chapter:
            parts.chapter = place.chapter
            parts.note = "The chapter was taken from earlier in the sermon."
        else:
            return None, place, max(end, name.end)

    # "John 146" can only be a chapter and a verse, because no book has so many chapters.
    run_together = parts.digits and parts.chapter > 99 and name.books != (PSALMS,)
    unclear = parts.first is None and not parts.labelled and not cue and not run_together
    kutoka = reader.word(name.start) == "kutoka" and not reader.has_cue(name.start)
    if kutoka and not (parts.first is not None and ":" in reader.words[name.start : end]):
        return None, place, name.end  # "kutoka" is also the everyday word "from"
    if unclear and (name.everyday or not name.exact) and not last_word:
        return None, place, end  # "Mark two people", "John one day"

    mention = reader.mention(name, parts, start, end)
    if mention:
        place = Place(mention.reference.book, mention.reference.chapter)
    return mention, place, end


def without_a_name(
    reader: Reader, parts: Parts, start: int, place: Place | None
) -> tuple[Mention | None, Place | None]:
    """ "Verse 16", or "chapter 8 verse 28", after the book was named earlier."""
    if not place:
        return None, place
    chapter = parts.chapter or place.chapter
    if not chapter:
        return None, place
    completed = replace(parts, chapter=chapter)
    name = Name((place.book,), start, start, exact=True, everyday=False)
    mention = reader.mention(name, completed, start, parts.end)
    if not mention:
        return None, place
    note = mention.note or "The book was named earlier in the sermon."
    place = Place(mention.reference.book, mention.reference.chapter)
    return replace(mention, certain=False, note=note), place
