import pytest

from app.speech.language import Word, evidence, find_languages


def spans(sentence, previous=None):
    words = [Word(text, n, n + 0.5) for n, text in enumerate(sentence.split())]
    return [(span.language, span.text) for span in find_languages(words, previous)]


@pytest.mark.parametrize(
    ("language", "sentence"),
    [
        ("sw", "tufungue biblia zetu katika kitabu cha warumi sura ya nane"),
        ("sw", "karibuni sana katika ibada ya leo"),
        ("en", "let us open our bibles to the book of romans"),
        ("en", "good morning church you are welcome"),
        # What the Kiswahili model really writes for spoken English
        ("en", "there are many beaches doe to awkland straddling of two harbort"),
    ],
)
def test_one_language_stays_one_line(language, sentence):
    assert spans(sentence) == [(language, sentence)]


def test_a_change_of_language_starts_a_new_line():
    assert spans("mungu ni mwema all the time") == [
        ("sw", "mungu ni mwema"),
        ("en", "all the time"),
    ]
    assert spans("open your bible to zaburi ishirini na tatu") == [
        ("en", "open your bible to"),
        ("sw", "zaburi ishirini na tatu"),
    ]


def test_a_borrowed_word_does_not_break_the_sentence():
    sentence = "sermon ya leo inahusu grace ya mungu"
    assert spans(sentence) == [("sw", sentence)]


def test_a_doubtful_word_follows_the_language_before_it():
    assert abs(evidence("hallelujah")) < 3  # both languages use it
    assert spans("hallelujah", "sw") == [("sw", "hallelujah")]
    assert spans("musa", "sw") == [("sw", "musa")]
    assert spans("musa", "en") == [("en", "musa")]


def test_confidence_is_low_for_a_doubtful_word_and_high_for_a_sentence():
    [doubtful] = find_languages([Word("musa", 0, 1)])
    [clear] = find_languages([Word(w, 0, 1) for w in "bwana yesu asifiwe sana".split()])
    assert 0.5 <= doubtful.confidence < 0.8 < clear.confidence <= 1


def test_nothing_heard_means_no_language():
    assert find_languages([]) == []
    assert evidence("123") == 0
