"""Dividing passages into slides must never change a word."""

import pytest

from app.config import Settings
from app.presentation.slides import (
    LETTERS,
    SHARE_OF_EACH,
    divide,
    divide_into,
    make_pages,
    make_pairs,
    page_with,
)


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


def read_chapters(bible):
    chapters = {}
    path = Settings().bibles_dir / f"{bible}.tsv"
    for line in path.read_text(encoding="utf-8").splitlines():
        book, chapter, verse, text = line.split("\t")
        chapters.setdefault((book, chapter), []).append((int(verse), text))
    return chapters


@pytest.mark.parametrize("first, second", [("neno", "kjv"), ("bsb", "neno"), ("web", "neno")])
def test_two_languages_always_show_the_same_verses(first, second):
    """Every chapter of the Bible, at every text size."""
    ours, theirs = read_chapters(first), read_chapters(second)
    for size, limit in LETTERS.items():
        for place, verses in ours.items():
            pages, others = make_pairs(verses, theirs[place], size)
            assert len(pages) == len(others)
            assert joined(pages) == dict(verses)
            both = dict(verses).keys() & dict(theirs[place]).keys()
            assert joined(others) == {n: t for n, t in theirs[place] if n in both}
            for page, other in zip(pages, others, strict=True):
                numbers = {piece.verse for piece in page}
                assert page and {piece.verse for piece in other} <= numbers
                longest = max(sum(len(p.text) for p in side) for side in (page, other))
                # A long verse is cut at a good place, so a part can be a little longer.
                assert longest <= limit * SHARE_OF_EACH * (1 if len(numbers) > 1 else 1.6)


def test_a_verse_with_few_words_is_not_cut_into_more_parts_than_words():
    assert divide_into("Jesus wept.", 5) == ["Jesus", "wept."]
    pages, others = make_pairs([(35, "Jesus wept.")], [(35, "word " * 200 + "end")], "large")
    assert len(pages) == len(others) == 2 and all(pages)


def test_a_verse_that_the_second_bible_leaves_out():
    pages, others = make_pairs([(36, "a"), (37, "b")], [(36, "c")], "large")
    assert [[piece.verse for piece in side[0]] for side in (pages, others)] == [[36, 37], [36]]
    assert make_pairs([(37, "b")], [], "large")[1] == [()]
