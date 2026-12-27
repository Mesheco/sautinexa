"""Makes quiz questions from Bible verses with fixed rules. No language model is used.

Every verse is copied from the stored Bibles, and a word is only ever taken out, never put in. Each
question holds the same verse in every language that the church has, so a learner can switch.
"""

import random
import re
import uuid
from collections import Counter
from dataclasses import dataclass
from functools import cached_property
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import BibleVerse
from app.scripture.parser import Reference

GAP = "_____"
MOST_VERSES = 5
SHORTEST, LONGEST = 6, 60  # words in a verse that suits a question
# Whole words of small letters. Names begin with a capital, and would give themselves away.
WORD = re.compile(r"(?<![\w’'-])[^\W\d_A-Z]{4,}(?![\w’'-])")

# Wrong answers come only from these lists. They are plain words that the Bibles use, and none of
# them is rude or hurtful, whichever verse it lands in.
WRONG_WORDS = {
    "en": """bread water light truth peace mercy grace faith hope love life heart mind house city
        field garden river mountain valley desert heaven earth stone tree fruit seed harvest sheep
        shepherd lamb fish table door gate road journey morning evening night summer winter rain
        wind voice word song book letter name people children brother sister father mother friend
        neighbour king kingdom servant teacher disciple prophet priest temple altar covenant
        promise commandment wisdom knowledge understanding patience kindness gentleness goodness
        strength power glory honour salvation righteousness holiness forgiveness thanksgiving
        joy gladness comfort rest work reward treasure silver gold crown clothing""",
    "sw": """mkate maji nuru kweli amani rehema neema imani tumaini upendo uzima moyo akili nyumba
        mji shamba bustani mlima bonde jangwa mbingu mbinguni dunia jiwe mawe matunda
        mbegu mavuno kondoo mchungaji samaki meza mlango lango njia safari asubuhi jioni usiku
        mvua upepo sauti neno maneno wimbo kitabu barua jina watu watoto ndugu baba mama rafiki
        jirani mfalme ufalme mtumishi mwalimu mwanafunzi nabii kuhani hekalu madhabahu agano ahadi
        amri hekima maarifa ufahamu uvumilivu wema upole nguvu utukufu heshima wokovu haki
        utakatifu msamaha shukrani furaha faraja pumziko kazi thawabu hazina fedha dhahabu taji
        mavazi""",
}
# Words that tell little about a verse, so they are taken out only when nothing better is there.
SMALL_WORDS = set(
    """shall shalt should would will unto upon with from into that this these those them they their
    then than there therefore thereof thee thou thine your yours which whom whose what when where
    while have hath hast having been being were also even every such some many much more most only
    beside because before after against among through over under neither either according
    himself themselves saying said saith come came went made make done like both
    kwa kama lakini kwamba kuwa kila yote wote zote vyote hayo haya hizo hizi hawa hao huyo huyu
    hiki hicho yule wale zile yale ambaye ambao ambayo ambalo jinsi hivyo hata bali maana kwani
    wala basi tena pia sana baada kabla katika juu chini ndani nje kati pamoja yeye mimi ninyi sisi
    wewe wangu yangu zangu langu wako yako zako lako wake yake zake lake wetu yetu zetu letu wenu
    yenu zenu lenu wenye yenye zenye mwenye ndiye ndiyo ndio ndivyo kisha ikiwa ingawa bila mbele
    nyuma alikuwa walikuwa ilikuwa atakuwa watakuwa itakuwa akasema wakasema yaani huku""".split()
)

PHRASES = {
    "en": {
        "gap": "Which word is missing?",
        "reference": "Where is this verse?",
        "true_false": "This verse is {place}. True or false?",
        "yes": "True",
        "no": "False",
    },
    "sw": {
        "gap": "Neno gani linakosekana?",
        "reference": "Mstari huu uko wapi?",
        "true_false": "Mstari huu ni {place}. Kweli au si kweli?",
        "yes": "Kweli",
        "no": "Si kweli",
    },
}

Question = dict[str, Any]


@dataclass(frozen=True)
class Book:
    """One book of one Bible."""

    verses: dict[tuple[int, int], str]

    @cached_property
    def counts(self) -> Counter[str]:
        return Counter(word for text in self.verses.values() for word in WORD.findall(text))


class Shelf:
    """The books that the questions need, read once each. `bibles` is a Bible for each language."""

    def __init__(self, session: Session, bibles: dict[str, str]) -> None:
        self._session = session
        self.bibles = bibles
        self._books: dict[tuple[str, int], Book] = {}

    def book(self, language: str, number: int) -> Book:
        if (language, number) not in self._books:
            query = select(BibleVerse.chapter, BibleVerse.verse, BibleVerse.text).where(
                BibleVerse.translation == self.bibles[language], BibleVerse.book == number
            )
            self._books[language, number] = Book(
                {(chapter, verse): text for chapter, verse, text in self._session.execute(query)}
            )
        return self._books[language, number]

    def last_verses(self, number: int, chapter: int) -> set[int | None]:
        query = select(func.max(BibleVerse.verse)).where(
            BibleVerse.translation.in_(self.bibles.values()),
            BibleVerse.book == number,
            BibleVerse.chapter == chapter,
        )
        return set(self._session.scalars(query.group_by(BibleVerse.translation)))


def suits(shelf: Shelf, number: int, place: tuple[int, int]) -> bool:
    for language in shelf.bibles:
        text = shelf.book(language, number).verses.get(place, "")
        if not SHORTEST <= len(text.split()) <= LONGEST or "[" in text:
            return False
    # A few chapters are numbered differently, so the same number is not the same verse there.
    return len(shelf.last_verses(number, place[0])) == 1


def choose_verses(
    shelf: Shelf, passages: list[Reference], chance: random.Random
) -> list[tuple[int, tuple[int, int]]]:
    """One verse from each passage, then a second from each, until there are enough."""
    piles = []
    for passage in passages:
        language = next(iter(shelf.bibles))
        places = [
            (chapter, verse)
            for chapter, verse in shelf.book(language, passage.book).verses
            if chapter == passage.chapter
            and (passage.first is None or passage.first <= verse <= (passage.last or passage.first))
        ]
        pile = [(passage.book, place) for place in places if suits(shelf, passage.book, place)]
        chance.shuffle(pile)
        piles.append(pile)
    chosen: list[tuple[int, tuple[int, int]]] = []
    for turn in range(MOST_VERSES):
        for pile in piles:
            if turn < len(pile) and pile[turn] not in chosen:
                chosen.append(pile[turn])
    return chosen[:MOST_VERSES]


def alike(one: str, other: str) -> bool:
    """True for words such as "love" and "loved", which could both seem right."""
    return one[:4] == other[:4] or one[-4:] == other[-4:]


def take_out_a_word(
    book: Book, language: str, place: tuple[int, int], chance: random.Random
) -> tuple[str, str, list[str]] | None:
    """The verse with a gap, the missing word, and three wrong words."""
    text = book.verses[place]
    known = WRONG_WORDS[language].split()
    here = Counter(word.lower() for word in re.findall(r"\w+", text))
    words = sorted({word for word in WORD.findall(text) if here[word.lower()] == 1})
    # First the words that carry the meaning, then the rarer words of the book.
    chance.shuffle(words)
    words.sort(key=lambda word: (word in SMALL_WORDS, word not in known, book.counts[word]))
    for answer in words[:3]:
        pool = [word for word in known if word not in here and not alike(word, answer)]
        chance.shuffle(pool)
        pool.sort(key=lambda word: abs(len(word) - len(answer)) > 3)
        wrong: list[str] = []
        for word in pool:
            if len(wrong) < 3 and not any(alike(word, other) for other in wrong):
                wrong.append(word)
        if len(wrong) == 3:
            return re.sub(rf"\b{answer}\b", GAP, text, count=1), answer, wrong
    return None


def make_question(
    shelf: Shelf, kind: str, number: int, place: tuple[int, int], chance: random.Random
) -> Question | None:
    here = Reference(number, *place)
    first = next(iter(shelf.bibles))
    # Real verses of the same book that say something else, in every language.
    others = [
        Reference(number, *other)
        for other in shelf.book(first, number).verses
        if other != place
        and all(
            shelf.book(language, number).verses.get(other)
            not in (None, shelf.book(language, number).verses[place])
            for language in shelf.bibles
        )
    ]
    if len(others) < 3:
        return None
    wrong = chance.sample(others, 3)
    answer = chance.randrange(2 if kind == "true_false" else 4)
    texts = {}
    for language, bible in shelf.bibles.items():
        book, say = shelf.book(language, number), PHRASES[language]
        verse, question = book.verses[place], say[kind]
        quote = verse
        if kind == "gap":
            taken = take_out_a_word(book, language, place, chance)
            if taken is None:
                return None
            quote, right, options = taken
            options = [*options[:answer], right, *options[answer:]]
        elif kind == "reference":
            options = [other.label(language) for other in wrong]
            options.insert(answer, here.label(language))
        else:
            claimed = here if answer == 0 else wrong[0]
            question = question.format(place=claimed.label(language))
            options = [say["yes"], say["no"]]
        texts[language] = {
            "question": question,
            "quote": quote,
            "options": options,
            "explanation": verse,
            "reference": here.label(language),
            "bible": bible,
        }
    return {
        "id": uuid.uuid4().hex,
        "kind": kind,
        "place": [number, *place],
        "answer": answer,
        "texts": texts,
    }


def suggest_questions(
    session: Session, bibles: dict[str, str], passages: list[Reference], chance: random.Random
) -> list[Question]:
    """Up to two questions for each verse. A question that shows the whole verse always comes after
    the one that hides a word of it."""
    shelf = Shelf(session, bibles)
    gaps, wholes = [], []
    for turn, (number, place) in enumerate(choose_verses(shelf, passages, chance)):
        gaps.append(make_question(shelf, "gap", number, place, chance))
        kind = "true_false" if turn % 2 else "reference"
        wholes.append(make_question(shelf, kind, number, place, chance))
    return [question for question in (*gaps, *wholes) if question]


def matches_the_bible(session: Session, question: Question) -> bool:
    """Checks a question again: its verse, word for word, and its answer."""
    if question["kind"] == "written":
        return True
    number, chapter, verse = question["place"]
    here = Reference(number, chapter, verse)
    for language, text in question["texts"].items():
        stored = session.get(BibleVerse, (text["bible"], number, chapter, verse))
        right = text["options"][question["answer"]]
        if stored is None or stored.text != text["explanation"]:
            return False
        if question["kind"] == "gap":
            sound = text["quote"].replace(GAP, right) == stored.text
        elif question["kind"] == "reference":
            sound = text["quote"] == stored.text and right == here.label(language)
        else:
            say = PHRASES[language]
            claim = say["true_false"].format(place=here.label(language))
            true = text["question"] == claim
            sound = text["quote"] == stored.text and right == say["yes" if true else "no"]
        if not sound:
            return False
    return True
