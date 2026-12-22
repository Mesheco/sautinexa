"""Dividing passages into slides must never change a word."""

import pytest

from app.config import Settings
from app.presentation.slides import LETTERS, divide, make_pages, page_with


def joined(pages):
    text = {}
    for page in pages:
        for piece in page:
            text.setdefault(piece.verse, []).append(piece.text)
    return {verse: " ".join(parts) for verse, parts in text.items()}


def test_short_verses_share_a_slide():
    pages = make_pages([(16, "a" * 100), (17, "b" * 100), (18, "c" * 100)], "large")
    assert [[piece.verse for piece in page] for page in pages] == [[16, 17], [18]]


def test_a_long_verse_is_cut_at_punctuation():
    text = "In the beginning was the Word, and the Word was with God; and the Word was God."
    assert divide(text, 60) == [
        "In the beginning was the Word,",
        "and the Word was with God; and the Word was God.",
    ]


def test_a_word_longer_than_a_slide_is_not_cut():
    assert divide("a" * 500, 180) == ["a" * 500]


@pytest.mark.parametrize("bible", ["kjv", "bsb", "web", "asv", "neno"])
def test_no_word_of_any_bible_is_lost_or_changed(bible):
    chapters = {}
    path = Settings().bibles_dir / f"{bible}.tsv"
    for line in path.read_text(encoding="utf-8").splitlines():
        book, chapter, verse, text = line.split("\t")
        chapters.setdefault((book, chapter), []).append((int(verse), text))
    for size, limit in LETTERS.items():
        for verses in chapters.values():
            pages = make_pages(verses, size)
            assert joined(pages) == dict(verses)
            assert all(sum(len(piece.text) for piece in page) <= limit for page in pages)


def test_changing_the_size_stays_at_the_same_words():
    text = "word " * 100 + "end"
    small = make_pages([(1, text)], "medium")
    big = make_pages([(1, text)], "extra")
    index = page_with(big, small[1][0])
    assert big[index][0].start <= small[1][0].start < big[index][0].start + len(big[index][0].text)
