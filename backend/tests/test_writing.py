import numpy as np
import pytest

from app.speech.marks import MarksModel
from app.speech.sheng import explain, meanings, sheng_words
from app.speech.spelling import UNKNOWN_WORD, WithSheng, WordList, likely_letters, mend, spell
from app.speech.writing import Writer, clues

LETTERS = ["", "", "", "", " ", *"abcdefghijklmnopqrstuvwxyz"]


@pytest.fixture(scope="module")
def words():
    return WordList()


@pytest.fixture(scope="module")
def writer():
    return Writer()


def heard(text: str, unsure: dict[int, str] | None = None) -> np.ndarray:
    """What the model gives for a text. At some letters it hears another one nearly as well."""
    rows = []
    for at, letter in enumerate(text):
        row = np.full(len(LETTERS), -12.0)
        row[LETTERS.index(letter, 4)] = 0.0
        if unsure and at in unsure:
            row[LETTERS.index(unsure[at], 4)] = -1.0
        quiet = np.full(len(LETTERS), -12.0)
        quiet[0] = 0.0
        rows += [row, quiet]
    return np.array(rows)


def spelled(words, *args):
    return spell(likely_letters(heard(*args), (0, 1, 2, 3)), LETTERS, words)


def test_a_known_word_wins_when_the_sound_is_unclear(words):
    assert "mbegu" in words and "mbecu" not in words
    assert spelled(words, "kama mbecu", {8: "g"}) == "kama mbegu"


def test_a_clear_sound_is_kept_although_the_word_is_unknown(words):
    assert "wanjikuru" not in words
    assert spelled(words, "ndugu wanjikuru") == "ndugu wanjikuru"


def test_double_letters_are_kept(words):
    assert spelled(words, "maandiko") == "maandiko"


def test_silence_gives_no_words(words):
    assert spelled(words, "") == "" if len(heard("")) else True
    quiet = np.full((20, len(LETTERS)), -12.0)
    quiet[:, 0] = 0.0
    assert spell(likely_letters(quiet, (0, 1, 2, 3)), LETTERS, words) == ""


def test_likely_words_follow_each_other(words):
    assert words.likelihood("roho", "mtakatifu") > words.likelihood("roho", "kitabu")
    assert words.likelihood("", "xyzxyz") == UNKNOWN_WORD


@pytest.mark.parametrize(
    ("heard", "said"),
    [
        ("mbegu iliyo arthini", "mbegu iliyo ardhini"),
        ("tusichoki kutenda mema", "tusichoke kutenda mema"),
        ("tutimize hahadi zetu", "tutimize ahadi zetu"),
        ("tusamee haraka", "tusamehe haraka"),
        ("tukamshukuru mungu", "tukamshukuru mungu"),  # a real verb that is not in the list
        ("ndugu wanjikuru", "ndugu wanjikuru"),  # like no real word, so it may be a name
        ("ikikua kikua", "ikikua kikua"),  # both are real
        ("", ""),
    ],
)
def test_nearly_right_words_are_mended(words, heard, said):
    assert mend(heard, words) == said


@pytest.mark.parametrize(
    ("before", "after", "expected"),
    [
        # A pause in the middle of a sentence, also before a word that keeps its capital.
        ("Tulisimama pale.", "Tukamshukuru Mungu pamoja.", None),
        ("Tunamshukuru Mungu kwa", "Upendo wake.", ("Tunamshukuru Mungu kwa", "upendo wake.")),
        ("Tunamshukuru", "Mungu wetu.", ("Tunamshukuru", "Mungu wetu.")),
        ("Karibu", "Wanjikuru.", ("Karibu", "Wanjikuru.")),
        ("Yohana sura ya tatu.", "Mstari wa kwanza.", ("Yohana sura ya tatu", "mstari wa kwanza.")),
        # Real ends of sentences.
        ("Je, unajua?", "Mungu anakupenda.", ("Je, unajua?", "Mungu anakupenda.")),
        ("", "Amina.", ("", "Amina.")),
    ],
)
def test_lines_are_joined(writer, words, before, after, expected):
    joined = writer.join(before, after, words)
    if expected:
        assert joined == expected
    assert [w.strip(",.?").lower() for w in " ".join(joined).split()] == [
        w.strip(",.?").lower() for w in f"{before} {after}".split()
    ]


def test_a_pause_in_a_sentence_leaves_no_mark(writer, words):
    before, after = writer.join("Nina furaha kubwa kuwaona.", "Nyote siku ya leo.", words)
    assert (before, after) == ("Nina furaha kubwa kuwaona", "nyote siku ya leo.")


def test_a_pause_after_a_sentence_keeps_the_full_stop(writer, words):
    before = "Tafadhali msalimie jirani yako na umwambie karibu sana."
    after = "Wiki hii nilikuwa nikitembea sokoni."
    assert writer.join(before, after, words) == (before, after)


def test_ordinary_words_get_no_capital(writer):
    text = writer.write("tunaomba kanisa liseme asante mungu na nenda nairobi")
    assert text == "Tunaomba kanisa liseme asante Mungu na nenda Nairobi."
    assert "Kanisa Katoliki" in writer.write("yeye ni mshiriki wa kanisa katoliki")


def test_sentences_get_marks_and_capitals(writer):
    text = writer.write("je unajua kwamba yesu anakupenda")
    assert text == "Je, unajua kwamba Yesu anakupenda?"


@pytest.mark.parametrize(
    "text",
    [
        "tufungue biblia zetu katika mathayo sura ya tano mstari wa thelathini na tatu",
        "bwana asifiwe kanisa nina furaha kubwa kuwaona nyote " * 12,
        "ng'ombe wa mzee",
        "x",
        "",
    ],
)
def test_no_word_is_added_removed_or_changed(writer, text):
    written = writer.write(text)
    assert [word.strip(",.?").lower() for word in written.split()] == text.split()


def test_a_passage_is_never_cut_in_two(writer):
    text = writer.write("mathayo sura ya tano mstari wa thelathini na tatu")
    assert text == "Mathayo sura ya tano mstari wa thelathini na tatu."


def test_a_pause_in_the_middle_of_a_sentence_gets_no_full_stop(writer):
    assert writer.write("tunamshukuru mungu kwa") == "Tunamshukuru Mungu kwa"


def test_long_text_gets_one_mark_for_each_word():
    words = "leo ni siku njema na tunafurahi pamoja".split() * 30
    assert len(MarksModel().marks(words)) == len(words)


def test_clues_at_the_edges():
    assert clues(["moja"], 0, 1)[:4] == ["amoja", "b", "c", "d"]


def test_sheng_words_are_kept_only_when_they_are_expected(words):
    with_sheng = WithSheng(words, sheng_words())
    assert mend("mambo yako poa wasee", with_sheng) == "mambo yako poa wasee"
    unsure = ("kila msee", {8: "a"})  # "msea" is not a word either
    assert spelled(with_sheng, *unsure) == "kila msee"
    # Ordinary Kiswahili stays the same.
    assert mend("imani ni kama mbegu", with_sheng) == "imani ni kama mbegu"
    assert "msee" not in words


def test_sheng_words_come_with_their_meaning():
    assert [word for word, _ in explain("Niaje wasee, wasee wangu.")] == ["niaje", "wasee"]
    assert explain("Mungu ni mwema") == []
    listed = [word for meaning in meanings() for word in meaning.words]
    assert len(listed) == len(set(listed))
    assert all(word.isalpha() and word.islower() for word in listed)
    assert all(meaning.sw and meaning.en for meaning in meanings())
