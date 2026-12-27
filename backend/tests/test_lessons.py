import random

import pytest
from sqlalchemy.orm import Session

from app.learning.questions import GAP, matches_the_bible, suggest_questions
from app.models import BibleVerse, Learner, QuizAttempt
from app.scripture.parser import Reference
from tests.test_sermons import add_passage, another_service, speak

BIBLES = {"sw": "NENO", "en": "KJV"}
ROMANS = Reference(45, 8, 28, 35)


@pytest.fixture
def lesson(client, service):
    """The address of a lesson that is not approved yet."""
    speak(client, service, "Grace is not a reward.")
    add_passage(client, service, "Romans 8:28-31")
    points = ["Grace is not a reward.", "God is at work"]
    client.put(f"{service}/record", json={"title": "Grace", "key_points": points})
    assert client.post(f"{service}/lesson").status_code == 201
    return f"{service}/lesson"


@pytest.fixture
def quiz(client, lesson):
    """An approved lesson, and the right answer to each of its questions."""
    questions = client.put(f"{lesson}/questions").json()["questions"]
    assert client.put(f"{lesson}/approval").status_code == 200
    return lesson, {question["id"]: question["answer"] for question in questions}


def finish(client, lesson, stage, nickname, answers, language="sw"):
    data = {"nickname": nickname, "language": language, "answers": answers}
    return client.put(f"{lesson}/quiz/{stage}", json=data)


def all_wrong(right):
    return {key: 1 if answer == 0 else 0 for key, answer in right.items()}


# Making questions


@pytest.mark.parametrize("seed", range(30))
def test_every_question_is_true_to_the_stored_bibles(client, seed):
    with Session(client.app.state.engine) as session:
        questions = suggest_questions(session, BIBLES, [ROMANS], random.Random(seed))
        assert len(questions) >= 8
        for question in questions:
            assert matches_the_bible(session, question)
            for language, text in question["texts"].items():
                stored = session.get(BibleVerse, (BIBLES[language], *question["place"])).text
                right = text["options"][question["answer"]]
                assert text["explanation"] == stored
                assert len(set(text["options"])) == len(text["options"])
                if question["kind"] == "gap":
                    assert text["quote"].count(GAP) == 1
                    assert text["quote"].replace(GAP, right) == stored
                    for option in text["options"]:
                        assert (option in stored.split()) <= (option == right)


@pytest.mark.parametrize("seed", range(10))
def test_a_whole_verse_is_never_shown_before_its_missing_word(client, seed):
    with Session(client.app.state.engine) as session:
        questions = suggest_questions(session, BIBLES, [ROMANS], random.Random(seed))
    kinds = [question["kind"] for question in questions]
    last_gap = max(i for i, kind in enumerate(kinds) if kind == "gap")
    assert "gap" not in kinds[last_gap + 1 :] and set(kinds[: last_gap + 1]) == {"gap"}


def test_a_changed_question_is_noticed(client):
    with Session(client.app.state.engine) as session:
        for question in suggest_questions(session, BIBLES, [ROMANS], random.Random(1)):
            count = len(question["texts"]["en"]["options"])
            other_answer = {**question, "answer": (question["answer"] + 1) % count}
            assert not matches_the_bible(session, other_answer)
            english = {**question["texts"]["en"], "explanation": "Something else."}
            changed = {**question, "texts": {**question["texts"], "en": english}}
            assert not matches_the_bible(session, changed)


# The lesson


def test_a_lesson_copies_the_record_and_says_where_each_part_is_from(client, service, lesson):
    made = client.get(lesson).json()
    assert made["title"] == "Grace"
    assert [(point["text"], point["word_for_word"]) for point in made["points"]] == [
        ("Grace is not a reward.", True),
        ("God is at work", False),
    ]
    assert made["passages"][0]["labels"] == {"sw": "Warumi 8:28-31", "en": "Romans 8:28-31"}
    assert "Mungu hutenda kazi" in made["passages"][0]["texts"]["sw"]
    assert made["objectives"] == made["discussion"] == made["questions"] == []
    assert any("Biblica" in licence for licence in made["licences"])
    assert client.post(lesson).status_code == 409


def test_without_a_sermon_there_is_no_lesson(client, service):
    assert client.get(f"{service}/lesson").json() is None
    refused = client.post(f"{service}/lesson")
    assert refused.status_code == 409 and "Approve a Bible passage" in refused.json()["detail"]
    assert client.put(f"{service}/lesson/questions").status_code == 404


def test_a_passage_that_was_not_approved_is_left_out(client, service):
    client.post(f"{service}/scripture", json={"passage": "John 3:16"})
    assert client.post(f"{service}/lesson").status_code == 409


def test_an_approved_lesson_does_not_change_with_the_record(client, service, quiz):
    client.put(f"{service}/record", json={"title": "Other", "key_points": []})
    made = client.get(quiz[0]).json()
    assert made["title"] == "Grace" and len(made["points"]) == 2


def test_the_teacher_writes_and_removes_questions(client, lesson):
    written = {
        "language": "sw",
        "question": "Neema ni nini?",
        "options": ["Zawadi", "Mshahara"],
        "answer": 0,
        "explanation": "Hatuilipii.",
    }
    assert client.post(f"{lesson}/questions", json=written).status_code == 201
    for wrong in ({"answer": 2}, {"options": ["Zawadi", "zawadi"]}, {"options": ["Zawadi"]}):
        assert client.post(f"{lesson}/questions", json=written | wrong).status_code == 422
    client.put(f"{lesson}/questions")
    questions = client.put(f"{lesson}/questions").json()["questions"]  # replaces only its own
    assert [question["kind"] for question in questions].count("written") == 1
    first = questions[0]["id"]
    left = client.delete(f"{lesson}/questions/{first}").json()["questions"]
    assert first not in [question["id"] for question in left] and len(left) == len(questions) - 1


# Approval


def test_learners_see_nothing_before_a_teacher_approves(client, lesson):
    assert client.put(f"{lesson}/approval").status_code == 409  # no questions yet
    client.put(f"{lesson}/questions")
    assert client.get(f"{lesson}/quiz").status_code == 409
    assert finish(client, lesson, "before", "Asha", {}).status_code == 409


def test_an_approved_lesson_can_change_only_after_it_is_opened_again(client, quiz):
    lesson, _ = quiz
    assert client.patch(lesson, json={"title": "New"}).status_code == 409
    assert client.put(f"{lesson}/questions").status_code == 409
    assert client.delete(f"{lesson}/approval").json()["approved_at"] is None
    changed = client.patch(lesson, json={"objectives": ["Know grace"]}).json()
    assert (changed["title"], changed["objectives"]) == ("Grace", ["Know grace"])


def test_a_question_that_no_longer_matches_the_bible_cannot_be_approved(client, lesson):
    client.put(f"{lesson}/questions")
    with Session(client.app.state.engine) as session:
        for number in range(28, 32):
            session.get(BibleVerse, ("KJV", 45, 8, number)).text += " More."
        session.commit()
    assert client.put(f"{lesson}/approval").status_code == 409


# The quiz


def test_the_quiz_does_not_give_away_its_answers(client, quiz):
    lesson, right = quiz
    shown = client.get(f"{lesson}/quiz").json()
    assert [question["id"] for question in shown["questions"]] == list(right)
    for question in shown["questions"]:
        assert question.keys() == {"id", "texts"}
        for text in question["texts"].values():
            assert text.keys() == {"question", "quote", "options"}
    first = finish(client, lesson, "before", "Asha", right).json()
    assert first == {"right": None, "total": len(right), "questions": []}


def test_the_change_counts_only_learners_who_did_both(client, quiz):
    lesson, right = quiz
    finish(client, lesson, "before", "Asha", all_wrong(right))
    finish(client, lesson, "before", "Juma", right)
    after = finish(client, lesson, "after", " asha ", right, "en").json()
    assert after["right"] == len(right) and len(after["questions"]) == len(right)

    results = client.get(f"{lesson}/learners").json()
    seen = {one["nickname"]: (one["before"], one["after"]) for one in results["learners"]}
    assert seen == {"Asha": (0, len(right)), "Juma": (len(right), None)}
    assert results["both"] == 1
    assert {(one["before"], one["after"]) for one in results["questions"]} == {(0, 1)}


def test_each_quiz_is_done_once_and_in_order(client, quiz):
    lesson, right = quiz
    assert finish(client, lesson, "after", "Asha", right).status_code == 409
    assert finish(client, lesson, "before", "Asha", {}).status_code == 422
    assert finish(client, lesson, "before", "Asha", dict.fromkeys(right, 9)).status_code == 422
    assert finish(client, lesson, "before", "Asha", right).status_code == 200
    assert finish(client, lesson, "before", "ASHA", right).status_code == 409
    assert finish(client, lesson, "after", "Asha", right).status_code == 200
    assert finish(client, lesson, "after", "Asha", right).status_code == 409


def test_results_can_be_deleted_for_one_learner_or_for_all(client, quiz):
    lesson, right = quiz
    for name in ("Asha", "Juma"):
        finish(client, lesson, "before", name, right)
    assert client.delete(f"{lesson}/approval").status_code == 409  # answers would not compare
    asha = client.get(f"{lesson}/learners").json()["learners"][0]
    assert client.delete(f"{lesson}/learners/{asha['id']}").status_code == 204
    assert client.get(lesson).json()["learners"] == 1
    client.delete(f"{lesson}/learners")
    with Session(client.app.state.engine) as session:
        assert session.query(Learner).count() == session.query(QuizAttempt).count() == 0
    assert client.delete(f"{lesson}/approval").status_code == 200
    assert client.delete(lesson).status_code == 204
    assert client.get(lesson).json() is None


def test_another_lesson_cannot_reach_these_learners(client, service, quiz):
    lesson, right = quiz
    finish(client, lesson, "before", "Asha", right)
    asha = client.get(f"{lesson}/learners").json()["learners"][0]
    other = another_service(client, service, "Other")
    add_passage(client, other, "John 3:16")
    client.post(f"{other}/lesson")
    client.delete(f"{other}/lesson/learners/{asha['id']}")
    client.delete(f"{other}/lesson/learners")
    assert client.get(lesson).json()["learners"] == 1
