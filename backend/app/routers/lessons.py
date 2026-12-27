"""Lessons: made from a sermon record, approved by a teacher, and measured with a quiz."""

import random
import uuid
from collections import Counter
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.access.rules import CurrentVisitor
from app.learning.questions import matches_the_bible, suggest_questions
from app.models import BibleTranslation, Church, Learner, Lesson, QuizAttempt, SermonRecord, utc_now
from app.routers.churches import CurrentChurch, CurrentService, DbSession
from app.routers.scripture import SERVICE
from app.schemas import (
    KeyPoint,
    LearnerRead,
    LearnersRead,
    LessonChange,
    LessonPassage,
    LessonQuestion,
    LessonRead,
    QuestionScore,
    QuestionWrite,
    QuizAnswers,
    QuizQuestion,
    QuizRead,
    QuizResult,
)
from app.scripture.bible import bible_for, passage
from app.scripture.parser import Reference
from app.sermons.record import inside, is_word_for_word, transcript, used_passages

router = APIRouter(prefix="/api", tags=["lessons"])
LESSON = f"{SERVICE}/lesson"
MOST_QUESTIONS = 30


def get_lesson(service: CurrentService, session: DbSession) -> Lesson:
    lesson = session.get(Lesson, service.id)
    if lesson is None:
        raise HTTPException(404, "This service has no lesson yet.")
    return lesson


CurrentLesson = Annotated[Lesson, Depends(get_lesson)]


def get_draft(lesson: CurrentLesson) -> Lesson:
    if lesson.approved_at:
        raise HTTPException(409, "This lesson is approved. Press Change the lesson first.")
    return lesson


def get_approved(lesson: CurrentLesson) -> Lesson:
    if not lesson.approved_at:
        raise HTTPException(409, "A teacher must approve this lesson first.")
    return lesson


Draft = Annotated[Lesson, Depends(get_draft)]
Approved = Annotated[Lesson, Depends(get_approved)]


def bibles_of(session: Session, church: Church) -> dict[str, str]:
    """The Bible that the church shows for each language."""
    found = {language: bible_for(session, church, language) for language in ("sw", "en")}
    return {language: code for language, code in found.items() if code}


def count_learners(session: Session, lesson: Lesson) -> int:
    query = select(func.count()).where(Learner.service_id == lesson.service_id)
    return session.scalar(query) or 0


def to_read(session: Session, church: Church, lesson: Lesson) -> LessonRead:
    bibles = bibles_of(session, church)
    lines = transcript(session, lesson.service_id)
    passages = []
    for numbers in lesson.passages:
        reference = Reference(*numbers)
        passages.append(
            LessonPassage(
                labels={language: reference.label(language) for language in bibles},
                texts={
                    language: " ".join(v.text for v in passage(session, code, reference))
                    for language, code in bibles.items()
                },
            )
        )
    quoted = {text["bible"] for q in lesson.questions for text in q["texts"].values()} - {""}
    if passages:
        quoted |= set(bibles.values())
    shown = session.scalars(
        select(BibleTranslation)
        .where(BibleTranslation.code.in_(quoted))
        .order_by(BibleTranslation.sort_order)
    )
    return LessonRead(
        title=lesson.title,
        objectives=lesson.objectives,
        points=[
            KeyPoint(text=point, word_for_word=is_word_for_word(point, lines))
            for point in lesson.points
        ],
        activities=lesson.activities,
        discussion=lesson.discussion,
        passages=passages,
        questions=[LessonQuestion.model_validate(question) for question in lesson.questions],
        approved_at=lesson.approved_at,
        approved_by=lesson.approved_by,
        learners=count_learners(session, lesson),
        licences=[f"{bible.name}: {bible.licence}" for bible in shown],
    )


@router.get(LESSON)
def read_lesson(
    church: CurrentChurch, service: CurrentService, session: DbSession
) -> LessonRead | None:
    lesson = session.get(Lesson, service.id)
    return to_read(session, church, lesson) if lesson else None


@router.post(LESSON, status_code=201)
def make_lesson(church: CurrentChurch, service: CurrentService, session: DbSession) -> LessonRead:
    """Copies the title, key points and passages of the sermon record. It makes up nothing."""
    if session.get(Lesson, service.id):
        raise HTTPException(409, "This service already has a lesson.")
    record = session.get(SermonRecord, service.id)
    references: list[Reference] = []
    for used in used_passages(session, service.id):
        # The same verse can be there twice, in Kiswahili and in English.
        if not any(inside(used.reference, other) for other in references):
            references.append(used.reference)
    points = record.key_points if record else []
    if not points and not references:
        raise HTTPException(
            409,
            "There is nothing to make a lesson from yet. Approve a Bible passage in Live service, "
            "or add key points in Sermon record.",
        )
    lesson = Lesson(
        service_id=service.id,
        title=(record.title if record else "") or service.name,
        points=points,
        passages=[[one.book, one.chapter, one.first, one.last] for one in references],
        objectives=[],
        activities=[],
        discussion=[],
        questions=[],
        approved_by="",
    )
    session.add(lesson)
    session.commit()
    return to_read(session, church, lesson)


@router.delete(LESSON, status_code=204)
def delete_lesson(lesson: CurrentLesson, session: DbSession) -> None:
    """Removes the lesson, its quiz and every learner's results. The sermon record stays."""
    session.execute(delete(Lesson).where(Lesson.service_id == lesson.service_id))
    session.commit()


@router.patch(LESSON)
def change_lesson(
    data: LessonChange, church: CurrentChurch, lesson: Draft, session: DbSession
) -> LessonRead:
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(lesson, key, value)
    session.commit()
    return to_read(session, church, lesson)


@router.put(f"{LESSON}/questions")
def suggest(church: CurrentChurch, lesson: Draft, session: DbSession) -> LessonRead:
    """New questions from the lesson's verses. The teacher's own questions stay."""
    own = [question for question in lesson.questions if question["kind"] == "written"]
    passages = [Reference(*numbers) for numbers in lesson.passages]
    made = suggest_questions(session, bibles_of(session, church), passages, random.Random())
    if not made:
        raise HTTPException(
            409,
            "SautiNexa found no verse here that suits a question. Approve a passage in Live "
            "service and make the lesson again, or write your own questions.",
        )
    lesson.questions = [*made, *own]
    session.commit()
    return to_read(session, church, lesson)


@router.post(f"{LESSON}/questions", status_code=201)
def write_question(
    data: QuestionWrite, church: CurrentChurch, lesson: Draft, session: DbSession
) -> LessonRead:
    if data.answer >= len(data.options):
        raise HTTPException(422, "Choose which answer is right.")
    if len({option.lower() for option in data.options}) < len(data.options):
        raise HTTPException(422, "Two answers are the same.")
    if len(lesson.questions) >= MOST_QUESTIONS:
        raise HTTPException(409, f"A quiz can have {MOST_QUESTIONS} questions at most.")
    text = {**data.model_dump(include={"question", "options", "explanation"}), "quote": ""}
    question = {
        "id": uuid.uuid4().hex,
        "kind": "written",
        "answer": data.answer,
        "texts": {data.language: {**text, "reference": "", "bible": ""}},
    }
    lesson.questions = [*lesson.questions, question]
    session.commit()
    return to_read(session, church, lesson)


@router.delete(f"{LESSON}/questions/{{question_id}}")
def remove_question(
    question_id: str, church: CurrentChurch, lesson: Draft, session: DbSession
) -> LessonRead:
    lesson.questions = [one for one in lesson.questions if one["id"] != question_id]
    session.commit()
    return to_read(session, church, lesson)


@router.put(f"{LESSON}/approval")
def approve(
    church: CurrentChurch, lesson: Draft, session: DbSession, visitor: CurrentVisitor
) -> LessonRead:
    if not lesson.questions:
        raise HTTPException(409, "Add at least one question before you approve.")
    if not all(matches_the_bible(session, question) for question in lesson.questions):
        raise HTTPException(
            409, "A question no longer matches the stored Bible. Press Suggest questions again."
        )
    lesson.approved_at = utc_now()
    lesson.approved_by = visitor.name
    session.commit()
    return to_read(session, church, lesson)


@router.delete(f"{LESSON}/approval")
def reopen(church: CurrentChurch, lesson: CurrentLesson, session: DbSession) -> LessonRead:
    """Lets the teacher change the lesson. Answers to other questions could not be compared."""
    if count_learners(session, lesson):
        raise HTTPException(
            409, "Learners have answered this quiz. Delete their results before you change it."
        )
    lesson.approved_at = None
    lesson.approved_by = ""
    session.commit()
    return to_read(session, church, lesson)


@router.get(f"{LESSON}/quiz")
def read_quiz(lesson: Approved) -> QuizRead:
    return QuizRead(
        title=lesson.title,
        questions=[QuizQuestion.model_validate(question) for question in lesson.questions],
    )


def score(lesson: Lesson, attempt: QuizAttempt) -> int:
    return sum(attempt.answers.get(one["id"]) == one["answer"] for one in lesson.questions)


@router.put(f"{LESSON}/quiz/{{stage}}")
def finish_quiz(
    stage: Literal["before", "after"], data: QuizAnswers, lesson: Approved, session: DbSession
) -> QuizResult:
    """Saves one learner's answers. Each quiz can be done once."""
    options = {
        one["id"]: len(next(iter(one["texts"].values()))["options"]) for one in lesson.questions
    }
    if data.answers.keys() != options.keys() or not all(
        0 <= chosen < options[key] for key, chosen in data.answers.items()
    ):
        raise HTTPException(422, "Answer every question first.")
    learner = session.scalar(
        select(Learner).where(
            Learner.service_id == lesson.service_id,
            func.lower(Learner.nickname) == data.nickname.lower(),
        )
    )
    if stage == "before":
        if learner:
            raise HTTPException(409, "Somebody already uses this nickname. Choose another one.")
        learner = Learner(service_id=lesson.service_id, nickname=data.nickname)
        session.add(learner)
        try:
            session.flush()
        except IntegrityError as error:
            session.rollback()
            raise HTTPException(409, "Somebody already uses this nickname.") from error
    elif learner is None:
        raise HTTPException(409, "Nobody did the first quiz with this nickname.")
    elif session.get(QuizAttempt, (learner.id, stage)):
        raise HTTPException(409, "This nickname has already finished both quizzes.")
    attempt = QuizAttempt(
        learner_id=learner.id, stage=stage, language=data.language, answers=data.answers
    )
    session.add(attempt)
    session.commit()
    total = len(lesson.questions)
    if stage == "before":
        return QuizResult(right=None, total=total, questions=[])
    questions = [LessonQuestion.model_validate(question) for question in lesson.questions]
    return QuizResult(right=score(lesson, attempt), total=total, questions=questions)


@router.get(f"{LESSON}/learners")
def read_learners(lesson: CurrentLesson, session: DbSession) -> LearnersRead:
    learners = session.scalars(
        select(Learner).where(Learner.service_id == lesson.service_id).order_by(Learner.created_at)
    ).all()
    attempts = {
        (attempt.learner_id, attempt.stage): attempt
        for attempt in session.scalars(
            select(QuizAttempt).join(Learner).where(Learner.service_id == lesson.service_id)
        )
    }
    both = [one.id for one in learners if (one.id, "after") in attempts]
    right: Counter[tuple[str, str]] = Counter(
        (question["id"], stage)
        for question in lesson.questions
        for stage in ("before", "after")
        for learner in both
        if attempts[learner, stage].answers.get(question["id"]) == question["answer"]
    )

    def result(learner: Learner, stage: str) -> int | None:
        attempt = attempts.get((learner.id, stage))
        return score(lesson, attempt) if attempt else None

    return LearnersRead(
        total=len(lesson.questions),
        learners=[
            LearnerRead(
                id=one.id,
                nickname=one.nickname,
                before=result(one, "before"),
                after=result(one, "after"),
            )
            for one in learners
        ],
        both=len(both),
        questions=[
            QuestionScore(
                id=one["id"], before=right[one["id"], "before"], after=right[one["id"], "after"]
            )
            for one in lesson.questions
        ],
    )


@router.delete(f"{LESSON}/learners", status_code=204)
def delete_learners(lesson: CurrentLesson, session: DbSession) -> None:
    session.execute(delete(Learner).where(Learner.service_id == lesson.service_id))
    session.commit()


@router.delete(f"{LESSON}/learners/{{learner_id}}", status_code=204)
def delete_learner(learner_id: uuid.UUID, lesson: CurrentLesson, session: DbSession) -> None:
    session.execute(
        delete(Learner).where(Learner.id == learner_id, Learner.service_id == lesson.service_id)
    )
    session.commit()
