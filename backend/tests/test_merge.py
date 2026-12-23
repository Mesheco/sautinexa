import pytest

from app.cloud.merge import merge

RECORD = {"title": "", "preacher": "", "summary": "", "topics": [], "key_points": []}


def record(**changes):
    return {**RECORD, **changes}


def test_different_fields_are_joined():
    merged = merge("record", RECORD, record(title="Neema"), record(preacher="Amani"))
    assert merged.here == merged.online == record(title="Neema", preacher="Amani")
    assert merged.ask == {}


def test_the_same_field_is_a_question_and_both_versions_are_kept():
    merged = merge("record", RECORD, record(title="Ours"), record(title="Theirs", topics=["Hope"]))
    assert merged.here == record(title="Ours", topics=["Hope"])
    assert merged.online == record(title="Theirs", topics=["Hope"])
    assert merged.ask == {"title": "Theirs"}


def test_clearing_a_field_is_also_a_change():
    before = record(summary="Old")
    merged = merge("record", before, record(), record(summary="New"))
    assert merged.ask == {"summary": "New"}


def test_an_open_question_stays_open_when_something_else_changes():
    base = record(title="Theirs")
    merged = merge(
        "record", base, record(title="Ours"), record(title="Theirs", preacher="A"), {"title"}
    )
    assert merged.ask == {"title": "Theirs"}
    assert merged.here["title"] == "Ours" and merged.here["preacher"] == "A"


@pytest.mark.parametrize(("ours", "theirs"), [("", "Words"), ("Words", "")])
def test_without_a_shared_past_words_win_over_nothing(ours, theirs):
    merged = merge("record", None, record(summary=ours), record(summary=theirs))
    assert merged.here["summary"] == merged.online["summary"] == "Words"
    assert merged.ask == {}


def test_without_a_shared_past_different_words_are_a_question():
    merged = merge("record", None, record(summary="One"), record(summary="Two"))
    assert merged.ask == {"summary": "Two"}


def test_a_deleted_line_never_comes_back():
    line = {"text": "Private"}
    for here, online in ((None, line), (line, None)):
        merged = merge("line", {"text": "Privat"}, here, online)
        assert merged.here is None and merged.online is None


def test_other_deleted_things_come_back_when_somebody_changed_them():
    changed = {"version": "2"}
    assert merge("image", {"version": "1"}, None, changed).here == changed
    assert merge("image", {"version": "1"}, changed, None).online == changed


def test_the_latest_decision_about_a_passage_wins_as_a_whole():
    base = {"status": "pending", "chapter": 8, "decided_at": None}
    approved = {"status": "approved", "chapter": 8, "decided_at": "2026-12-27T09:00:00+00:00"}
    rejected = {"status": "rejected", "chapter": 9, "decided_at": "2026-12-27T09:05:00+00:00"}
    assert merge("passage", base, approved, rejected).here == rejected
    assert merge("passage", base, rejected, approved).online == rejected
    assert merge("passage", base, {**base, "chapter": 9}, approved).here == approved


def test_an_ended_session_stays_ended():
    base = {"model": "a", "ended_at": None}
    ended = {"model": "a", "ended_at": "2026-12-27T09:00:00+00:00"}
    assert merge("session", base, base, ended).here == ended
    assert merge("session", base, ended, base).online == ended


def test_the_online_design_wins():
    base = {"theme": "night", "font": "clean"}
    merged = merge("style", base, {"theme": "blue", "font": "round"}, {**base, "theme": "wine"})
    assert merged.here == merged.online == {"theme": "wine", "font": "round"}
