from pathlib import Path

import pytest

from app.config import Settings
from app.scripture.parser import Place, Reference, find_references


def read_chapters(folder: Path) -> dict[tuple[int, int], int]:
    chapters: dict[tuple[int, int], int] = {}
    for file in folder.glob("*.tsv"):
        for line in file.read_text(encoding="utf-8").splitlines():
            book, chapter, verse, _ = line.split("\t")
            key = (int(book), int(chapter))
            chapters[key] = max(chapters.get(key, 0), int(verse))
    return chapters


CHAPTERS = read_chapters(Settings().bibles_dir)


def found(text, place=None):
    return find_references(text, CHAPTERS, place)[0]


def labels(text, place=None):
    return [mention.reference.label() for mention in found(text, place)]


@pytest.mark.parametrize(
    ("spoken", "expected"),
    [
        ("Open your Bible to John chapter three verse sixteen.", ["John 3:16"]),
        ("Read Romans eight, verses twenty-eight to thirty.", ["Romans 8:28-30"]),
        ("First Corinthians thirteen.", ["1 Corinthians 13"]),
        ("Matthew chapter five from verse one.", ["Matthew 5:1"]),
        ("Turn to Zaburi ishirini na tatu", ["Psalm 23"]),
        ("Kitabu cha Warumi sura ya nane mstari wa kwanza.", ["Romans 8:1"]),
        ("Romans 828", ["Romans 8:28"]),
        ("kitabu ja warumi nane ishirinna nane", ["Romans 8:28"]),
        ("John 3:16", ["John 3:16"]),
        ("John 3.16", ["John 3:16"]),
        ("John 3:16-18", ["John 3:16-18"]),
        ("John 3, 16", ["John 3:16"]),
        ("John chapter 3. Verse 16.", ["John 3:16"]),
        ("John 316", ["John 3:16"]),
        ("Psalm 119", ["Psalm 119"]),
        ("Psalm 119:105", ["Psalm 119:105"]),
        ("Psalm one nineteen verse one oh five", ["Psalm 119:105"]),
        ("Psalm one twenty one", ["Psalm 121"]),
        ("Psalm 1231", ["Psalm 123:1"]),
        ("Genesis 112", ["Genesis 1:12"]),
        ("the 23rd Psalm", ["Psalm 23"]),
        ("the twenty-third psalm", ["Psalm 23"]),
        ("the third chapter of John verse 16", ["John 3:16"]),
        ("verse 16 of John chapter 3", ["John 3:16"]),
        ("2 Timothy 3:16", ["2 Timothy 3:16"]),
        ("Second Timothy chapter three verses sixteen and seventeen", ["2 Timothy 3:16-17"]),
        ("the second letter to Timothy chapter 1 verse 7", ["2 Timothy 1:7"]),
        ("First John 1:9", ["1 John 1:9"]),
        ("1 John chapter 4 verse 8", ["1 John 4:8"]),
        ("I John 4:8", ["1 John 4:8"]),
        ("Wakorintho wa kwanza kumi na tatu nne", ["1 Corinthians 13:4"]),
        (
            "wakorintho wa kwanza sura ya kumi na tatu mstari wa nne hadi wa saba",
            ["1 Corinthians 13:4-7"],
        ),
        (
            "waraka wa pili kwa wakorintho sura ya tano mstari wa kumi na saba",
            ["2 Corinthians 5:17"],
        ),
        ("petro wa kwanza tano saba", ["1 Peter 5:7"]),
        ("yohana wa kwanza nne nane", ["1 John 4:8"]),
        ("yohana tatu kumi na sita", ["John 3:16"]),
        ("yohana sura ya tatu mstari wa kumi na sita", ["John 3:16"]),
        ("injili ya yohana sura ya kwanza", ["John 1"]),
        ("yohana mlango wa tatu aya ya kumi na sita", ["John 3:16"]),
        ("zaburi ya mia moja na kumi na tisa mstari wa mia moja na tano", ["Psalm 119:105"]),
        ("zaburi mia moja ishirini na moja", ["Psalm 121"]),
        ("mathayo sita thelathini na tatu", ["Matthew 6:33"]),
        ("kitabu cha kutoka sura ya ishirini", ["Exodus 20"]),
        ("soma kutoka yohana tatu kumi na sita", ["John 3:16"]),
        ("ufunuo wa yohana tatu ishirini", ["Revelation 3:20"]),
        ("matendo ya mitume sura ya pili", ["Acts 2"]),
        ("mithali tatu tano na sita", ["Proverbs 3:5-6"]),
        ("isaya arobaini thelathini na moja", ["Isaiah 40:31"]),
        ("mwanzo moja moja", ["Genesis 1:1"]),
        ("Jude 24", ["Jude 1:24"]),
        ("Jude verse 3", ["Jude 1:3"]),
        ("Philemon 6", ["Philemon 1:6"]),
        ("Mark 99", ["Mark 9:9"]),
        ("Corinthians 13", ["1 Corinthians 13"]),
        ("Corinthians chapter 15", ["1 Corinthians 15"]),
        ("Ephesian 2 8", ["Ephesians 2:8"]),
        ("Philippines 4:13", ["Philippians 4:13"]),
        ("Romance 8 28", ["Romans 8:28"]),
        ("Hebrews 11 1", ["Hebrews 11:1"]),
        ("Isaiah 53 verse 5 and Hebrews 9 verse 22", ["Isaiah 53:5", "Hebrews 9:22"]),
        ("Romans 8 and 9", ["Romans 8"]),
        ("Acts 2:38 through 41", ["Acts 2:38-41"]),
        ("John 7:53 to 8:11", ["John 7:53"]),
        ("Matthew 5:3, 4, 5", ["Matthew 5:3-5"]),
        ("In John 3, 16 is the verse", ["John 3:16"]),
        ("Psalm 23 from verse 1 to verse 4", ["Psalm 23:1-4"]),
        ("Deuteronomy twenty eight one to fourteen", ["Deuteronomy 28:1-14"]),
        ("Exodus chapter twenty", ["Exodus 20"]),
        ("Job 1", ["Job 1"]),
        ("wagalatia tano ishirini na mbili na ishirini na tatu", ["Galatians 5:22-23"]),
        ("waefeso sita kumi mpaka kumi na nane", ["Ephesians 6:10-18"]),
        ("wafilip nne kumi na tatu", ["Philippians 4:13"]),
        ("waebrania kumi na moja sita", ["Hebrews 11:6"]),
        ("kumbukumbu la torati sura ya sita mstari wa nne", ["Deuteronomy 6:4"]),
        ("Second Chronicles seven fourteen", ["2 Chronicles 7:14"]),
        ("mambo ya nyakati ya pili saba kumi na nne", ["2 Chronicles 7:14"]),
        ("Song of Solomon 2:4", ["Song of Solomon 2:4"]),
        ("Third John verse 2", ["3 John 1:2"]),
        ("Romans 12:1-2 says", ["Romans 12:1-2"]),
        ("Joshua 1:8 to 9", ["Joshua 1:8-9"]),
        ("Luke chapter 4, verse 18 to 19.", ["Luke 4:18-19"]),
        ("In 2 Kings 5", ["2 Kings 5"]),
        ("the first chapter of the book of Genesis", ["Genesis 1"]),
        (
            "We are in the book of Romans, chapter 8, and I want us to read verse 28.",
            ["Romans 8", "Romans 8:28"],
        ),
        # What the speech models really wrote when these were spoken
        ("Please turn with me to 1 Corinthians 10-13.", ["1 Corinthians 10:13"]),
        ("2 Chronicles 7-14", ["2 Chronicles 7:14"]),
        ("Habacuck Chapter 2 verse 2", ["Habakkuk 2:2"]),
        (
            "tufungudi dijia zetu katikaluka sura ya kumi na tano mstari wa kumi na moja",
            ["Luke 15:11"],
        ),
        ("warumbi nane shirini nanane", ["Romans 8:28"]),
        ("wa filipi nne kumi na tatu", ["Philippians 4:13"]),
        ("kumbukumbu na torati sura ya sita mstari wanne", ["Deuteronomy 6:4"]),
        ("matendo ya mitume suu ya pili mstali wa arobaini na mbili", ["Acts 2:42"]),
        ("ufunuo wa yohanasura ya tatu mstari wa ishirini", ["Revelation 3:20"]),
        ("malakisula ya tatu mstari wa kumi", ["Malachi 3:10"]),
        ("injili ya maarko sura ya kumi mstari wa arubaini na tano", ["Mark 10:45"]),
        ("wakorinto wapili sura ya tano mstari wa kumi na saba", ["2 Corinthians 5:17"]),
        ("watesalunike wa kwanza sura na tano mstari wa kumi na sita", ["1 Thessalonians 5:16"]),
        ('John 146 is where Jesus says, "I am the way."', ["John 1:46"]),
    ],
)
def test_references_are_understood(spoken, expected):
    assert labels(spoken) == expected


@pytest.mark.parametrize(
    "spoken",
    [
        "kutoka mstari wa tatu",
        "tulitoka kutoka ishirini na tatu",
        "mwanzo wa mwaka tulikuwa watu wawili",
        "Mark two people who came",
        "John one day went home",
        "John was twenty when he met Mark and Luke",
        "James and John had 3 boats",
        "There were numbers 10 people",
        "We had 3 numbers",
        "Daniel is 3 years old",
        "I got a job 1 year ago",
        "the judges 3 of them said",
        "Yesu akawaambia wanafunzi wake kumi na wawili",
        "watu mia tano walikuja",
        "Chapter 5 is long",
        "Kutoka kabila la Yuda 12,000 walitiwa muhuri",
        "walikuwa wanaume 4,000, bila kuhesabu wanawake",
        "mpaka nyakati saba zipite juu yake",
    ],
)
def test_ordinary_speech_is_left_alone(spoken):
    assert labels(spoken) == []


@pytest.mark.parametrize(
    ("spoken", "best", "others"),
    [
        ("Romans 828", "Romans 8:28", []),
        ("John 146 is the verse", "John 1:46", ["John 14:6"]),
        ("Genesis 112", "Genesis 1:12", ["Genesis 11:2"]),
        ("Corinthians 13", "1 Corinthians 13", ["2 Corinthians 13"]),
        ("Psalm one twenty one", "Psalm 121", ["Psalm 12:1"]),
        ("kitabu ja warumi nane ishirinna nane", "Romans 8:28", []),
    ],
)
def test_guesses_are_marked_and_offer_the_other_possibilities(spoken, best, others):
    [mention] = found(spoken)
    assert mention.reference.label() == best
    assert [other.label() for other in mention.alternatives] == others
    assert not mention.certain


def test_a_clear_reference_is_certain():
    [mention] = found("Open your Bible to John chapter three verse sixteen.")
    assert mention.certain
    assert mention.heard == "John chapter three verse sixteen"


def test_a_verse_that_does_not_exist_is_never_returned():
    [mention] = found("John 3:99")
    assert mention.reference.label() == "John 3"
    assert mention.note == "John 3 has only 36 verses. Check the verse."
    assert not mention.certain


def test_every_verse_that_exists_can_be_named_in_digits():
    for (book, chapter), last in CHAPTERS.items():
        for language in ("en", "sw"):
            wanted = Reference(book, chapter, last)
            [mention] = found(f"book {wanted.label(language)}")
            assert mention.reference == wanted


def test_the_chapter_and_verse_can_come_in_later_lines():
    place = None
    heard = []
    for line in ("We are in the book of Romans.", "Chapter eight.", "Verse twenty-eight."):
        mentions, place = find_references(line, CHAPTERS, place)
        heard += mentions
    assert [mention.reference.label() for mention in heard] == ["Romans 8", "Romans 8:28"]
    assert not any(mention.certain for mention in heard)
    assert labels("mstari wa tisa", Place(45, 8)) == ["Romans 8:9"]
    assert labels("verse twenty-eight") == []


def test_kiswahili_names_are_used_for_kiswahili():
    [mention] = found("wakorintho wa kwanza sura ya kumi na tatu mstari wa nne hadi wa saba")
    assert mention.reference.label("sw") == "1 Wakorintho 13:4-7"


def test_numbers_and_labels_that_the_kiswahili_model_misspells():
    assert labels("isaya sura ya aroba ini mstari wa thelathini na moja") == ["Isaiah 40:31"]
    assert labels("mathayo sura ya tano mskari wa tatu") == ["Matthew 5:3"]


@pytest.mark.parametrize(
    "line",
    [
        "isaya sura ya arbini mstari wa tano",  # the book is known, but not its chapter
        "sura ya arbini mstari wa tano",
    ],
)
def test_a_chapter_that_was_not_understood_never_means_the_one_before(line):
    assert "Matthew 5:5" not in labels(line, Place(40, 5))


def test_this_chapter_still_means_the_one_before():
    assert labels("katika sura hii mstari wa tatu", Place(40, 5)) == ["Matthew 5:3"]


@pytest.mark.parametrize(
    "line",
    [
        "tusome kutoka hiyo na sura ya kwanza mstari wa nne",
        "tusome kutoka petu wa kwanza sura ya pili mstari wa nane",
    ],
)
def test_from_an_unknown_book_is_not_exodus(line):
    assert not [label for label in labels(line) if label.startswith("Exodus")]


def test_exodus_is_still_found():
    assert labels("tusome kutoka sura ya ishirini mstari wa tatu") == ["Exodus 20:3"]
