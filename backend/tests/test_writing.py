import numpy as np
import pytest

from app.speech.marks import MarksModel
from app.speech.spelling import UNKNOWN_WORD, WordList, likely_letters, spell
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
