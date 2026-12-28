"""Database tables. After changing this file, create a migration (see README)."""

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    LargeBinary,
    MetaData,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class UtcDateTime(TypeDecorator):
    """Stores times in UTC. SQLite has no time zones, so we convert both ways."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("A time zone is required")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def utc_now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    # Predictable constraint names, so later migrations can refer to them.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class BibleTranslation(Base):
    """A Bible that may legally be shown. Its text is loaded from app/scripture/bibles."""

    __tablename__ = "bible_translations"
    __table_args__ = (
        CheckConstraint("language IN ('en', 'sw')", name="language_known"),
        CheckConstraint("length(trim(licence)) > 0", name="licence_not_blank"),
    )

    code: Mapped[str] = mapped_column(String(16), primary_key=True)  # such as "KJV"
    name: Mapped[str] = mapped_column(String(120))
    language: Mapped[str] = mapped_column(String(8))
    licence: Mapped[str] = mapped_column(Text)  # shown to the operator
    source: Mapped[str] = mapped_column(Text)
    # Identifies the exact text, so that a corrected edition replaces the old one.
    version: Mapped[str] = mapped_column(String(64))
    sort_order: Mapped[int]


class BibleVerse(Base):
    __tablename__ = "bible_verses"
    __table_args__ = (
        CheckConstraint("book BETWEEN 1 AND 66", name="book_known"),
        CheckConstraint("chapter > 0 AND verse > 0", name="numbers_above_zero"),
        CheckConstraint("length(trim(text)) > 0", name="text_not_blank"),
    )

    translation: Mapped[str] = mapped_column(
        ForeignKey("bible_translations.code", ondelete="CASCADE"), primary_key=True
    )
    book: Mapped[int] = mapped_column(primary_key=True)  # 1 is Genesis, 66 is Revelation
    chapter: Mapped[int] = mapped_column(primary_key=True)
    verse: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str] = mapped_column(Text)


class Church(Base):
    __tablename__ = "churches"
    __table_args__ = (
        UniqueConstraint("name"),
        CheckConstraint("length(trim(name)) > 0", name="name_not_blank"),
    )

    # Random IDs, so records made offline on two computers never clash when they sync.
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120))
    location: Mapped[str | None] = mapped_column(String(120))
    # Which Bible to show for each language. Empty means the first one that is installed.
    english_bible: Mapped[str | None] = mapped_column(String(16))
    kiswahili_bible: Mapped[str | None] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)


class Campus(Base):
    """One of the places where a church meets."""

    __tablename__ = "campuses"
    __table_args__ = (CheckConstraint("length(trim(name)) > 0", name="name_not_blank"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # Two computers that were apart can each add "Main", so the API checks the name, not the table.
    church_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("churches.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    location: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)


class Service(Base):
    """One church service, such as "Sunday first service" on a given date."""

    __tablename__ = "services"
    __table_args__ = (
        UniqueConstraint("church_id", "starts_at", "name"),
        CheckConstraint("length(trim(name)) > 0", name="name_not_blank"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    church_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("churches.id", ondelete="RESTRICT"))
    campus_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("campuses.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    starts_at: Mapped[datetime] = mapped_column(UtcDateTime)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)


class AudioSession(Base):
    """One press of Start listening. Only the words are saved, never the sound."""

    __tablename__ = "audio_sessions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    service_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("services.id", ondelete="RESTRICT"), index=True
    )
    language: Mapped[str] = mapped_column(String(8))  # "en", "sw", or "auto" to detect it
    # Which model wrote the text, so results from different models can be compared later.
    model: Mapped[str] = mapped_column(String(80))
    started_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
    # Stays empty if SautiNexa was closed while listening.
    ended_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class TranscriptSegment(Base):
    """One line of the transcript, timed from the start of its audio session."""

    __tablename__ = "transcript_segments"
    __table_args__ = (
        UniqueConstraint("audio_session_id", "start_ms"),
        CheckConstraint("start_ms >= 0 AND end_ms > start_ms", name="times_in_order"),
        CheckConstraint("length(trim(text)) > 0", name="text_not_blank"),
        CheckConstraint("language IN ('en', 'sw')", name="language_known"),
        CheckConstraint(
            "language_confidence BETWEEN 0.5 AND 1", name="language_confidence_in_range"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    audio_session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("audio_sessions.id", ondelete="RESTRICT")
    )
    start_ms: Mapped[int]
    end_ms: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(8))
    # Empty when the operator chose the language.
    language_confidence: Mapped[float | None]
    # What SautiNexa first wrote. Empty unless a person corrected the line.
    heard: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)


class ScriptureDetection(Base):
    """A Bible passage that was heard or typed, and what the operator decided about it."""

    __tablename__ = "scripture_detections"
    __table_args__ = (
        CheckConstraint(
            "found_by IN ('reference', 'quotation', 'operator')", name="found_by_known"
        ),
        CheckConstraint("status IN ('pending', 'approved', 'rejected')", name="status_known"),
        CheckConstraint("language IN ('en', 'sw')", name="language_known"),
        CheckConstraint("book BETWEEN 1 AND 66 AND chapter > 0", name="passage_known"),
        CheckConstraint("first_verse > 0", name="first_verse_above_zero"),
        CheckConstraint("last_verse > first_verse", name="verses_in_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    service_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("services.id", ondelete="RESTRICT"), index=True
    )
    # Empty when the operator typed it, or deleted the line afterwards.
    segment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("transcript_segments.id", ondelete="SET NULL"), index=True
    )
    spoken_at: Mapped[datetime] = mapped_column(UtcDateTime)
    found_by: Mapped[str] = mapped_column(String(16))
    heard: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(8))
    book: Mapped[int]
    chapter: Mapped[int]
    first_verse: Mapped[int | None]  # empty means the whole chapter
    last_verse: Mapped[int | None]  # empty means a single verse
    certain: Mapped[bool]
    note: Mapped[str] = mapped_column(Text)  # why it needs checking
    alternatives: Mapped[list[str]] = mapped_column(JSON)
    # What SautiNexa first understood. It differs from the passage when the operator corrected it.
    first_understood: Mapped[str] = mapped_column(String(80))
    translation: Mapped[str] = mapped_column(ForeignKey("bible_translations.code"))
    status: Mapped[str] = mapped_column(String(16), default="pending")
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
    decided_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class ChurchStyle(Base):
    """How a church's slides look. A church without a row has the usual look."""

    __tablename__ = "church_styles"
    __table_args__ = (
        CheckConstraint(
            "theme IN ('night', 'blue', 'green', 'wine', 'paper', 'picture')", name="theme_known"
        ),
        CheckConstraint("font IN ('clean', 'classic', 'round')", name="font_known"),
        CheckConstraint("text_size IN ('medium', 'large', 'extra')", name="text_size_known"),
    )

    church_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("churches.id", ondelete="CASCADE"), primary_key=True
    )
    theme: Mapped[str] = mapped_column(String(16))
    font: Mapped[str] = mapped_column(String(16))
    text_size: Mapped[str] = mapped_column(String(16))
    # Shows each verse in Kiswahili and English together. Empty, as before 0.12.0, means no.
    both_languages: Mapped[bool | None]


class ChurchImage(Base):
    """A church's logo or background picture. Kept here, so a backup includes it."""

    __tablename__ = "church_images"
    __table_args__ = (CheckConstraint("kind IN ('logo', 'background')", name="kind_known"),)

    church_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("churches.id", ondelete="CASCADE"), primary_key=True
    )
    kind: Mapped[str] = mapped_column(String(16), primary_key=True)
    media_type: Mapped[str] = mapped_column(String(32))
    version: Mapped[str] = mapped_column(String(16))  # changes with the picture
    data: Mapped[bytes] = mapped_column(LargeBinary)


class ProjectedSlide(Base):
    """A passage that the congregation saw, and when."""

    __tablename__ = "projected_slides"
    __table_args__ = (
        CheckConstraint("book BETWEEN 1 AND 66 AND chapter > 0", name="passage_known"),
        CheckConstraint("first_verse > 0", name="first_verse_above_zero"),
        CheckConstraint("last_verse > first_verse", name="verses_in_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    service_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("services.id", ondelete="RESTRICT"), index=True
    )
    # Empty when the operator moved on to a verse beside the approved passage.
    detection_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("scripture_detections.id", ondelete="SET NULL"), index=True
    )
    translation: Mapped[str] = mapped_column(ForeignKey("bible_translations.code"))
    book: Mapped[int]
    chapter: Mapped[int]
    first_verse: Mapped[int]
    last_verse: Mapped[int | None]  # empty means a single verse
    shown_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
    # When it was hidden, cleared or replaced. Stays empty if SautiNexa was closed while showing it.
    ended_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class SermonRecord(Base):
    """What a church keeps about the sermon of one service, besides the transcript."""

    __tablename__ = "sermon_records"

    service_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("services.id", ondelete="RESTRICT"), primary_key=True
    )
    title: Mapped[str] = mapped_column(String(160), default="")
    preacher: Mapped[str] = mapped_column(String(120), default="")
    summary: Mapped[str] = mapped_column(Text, default="")  # written by a person
    topics: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Sentences from the transcript, or a person's own words. The API says which is which.
    key_points: Mapped[list[str]] = mapped_column(JSON, default=list)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now, onupdate=utc_now)


# How SautiNexa performed. These three belong to the computer that measured, so they do not sync.
# They hold no words from a sermon.


class ListeningMeasurement(Base):
    """What one press of Start listening asked of the computer."""

    __tablename__ = "listening_measurements"

    audio_session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("audio_sessions.id", ondelete="CASCADE"), primary_key=True
    )
    app_version: Mapped[str] = mapped_column(String(20))
    audio_seconds: Mapped[float]
    # For each piece of speech, from its end until its words and passages were ready.
    delays_ms: Mapped[list[int]] = mapped_column(JSON)
    cpu_percent: Mapped[float]
    memory_mb: Mapped[int]
    cores: Mapped[int]
    computer_memory_mb: Mapped[int]


class VoiceTest(Base):
    """Somebody read a known text aloud, and SautiNexa counted its mistakes."""

    __tablename__ = "voice_tests"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    church_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("churches.id", ondelete="CASCADE"), index=True
    )
    made_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
    app_version: Mapped[str] = mapped_column(String(20))
    reading: Mapped[str] = mapped_column(String(16))  # see app/pilot/readings.py
    language: Mapped[str] = mapped_column(String(8))  # what the operator chose: en, sw or auto
    model: Mapped[str] = mapped_column(String(80))
    microphone: Mapped[str] = mapped_column(String(200))
    total: Mapped[int]  # words or passages in the text
    mistakes: Mapped[int]  # wrong, missing and extra words, or passages that were missed
    wrong_passages: Mapped[int]  # passages that nobody said
    typical_delay_ms: Mapped[int | None]


class ServiceCheck(Base):
    """What only a person could count in a service."""

    __tablename__ = "service_checks"
    __table_args__ = (
        CheckConstraint("missed >= 0", name="missed_not_negative"),
        CheckConstraint("wrong_on_screen >= 0", name="wrong_not_negative"),
    )

    service_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("services.id", ondelete="CASCADE"), primary_key=True
    )
    # Passages that the speaker named or read, and SautiNexa did not show.
    missed: Mapped[int | None]
    # Wrong passages that the congregation saw.
    wrong_on_screen: Mapped[int | None]


# Lessons and quizzes. They stay on this computer and in its backups, and do not sync, because they
# say how a person did. A learner is known by a nickname only.


class Lesson(Base):
    """What a teacher made from the sermon of one service."""

    __tablename__ = "lessons"

    service_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("services.id", ondelete="CASCADE"), primary_key=True
    )
    title: Mapped[str] = mapped_column(String(160))
    # Copied from the sermon record, so that a later change there cannot change an approved lesson.
    points: Mapped[list[str]] = mapped_column(JSON)
    passages: Mapped[list[list[int | None]]] = mapped_column(JSON)  # book, chapter, first, last
    objectives: Mapped[list[str]] = mapped_column(JSON, default=list)
    activities: Mapped[list[str]] = mapped_column(JSON, default=list)
    discussion: Mapped[list[str]] = mapped_column(JSON, default=list)
    questions: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    # Empty until a teacher approves the lesson. Learners see nothing before that.
    approved_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    approved_by: Mapped[str] = mapped_column(String(120), default="")


class Learner(Base):
    __tablename__ = "learners"
    __table_args__ = (UniqueConstraint("service_id", "nickname"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    service_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lessons.service_id", ondelete="CASCADE")
    )
    nickname: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)


class QuizAttempt(Base):
    """One learner's answers, before or after the lesson."""

    __tablename__ = "quiz_attempts"
    __table_args__ = (CheckConstraint("stage IN ('before', 'after')", name="stage_known"),)

    learner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("learners.id", ondelete="CASCADE"), primary_key=True
    )
    stage: Mapped[str] = mapped_column(String(8), primary_key=True)
    language: Mapped[str] = mapped_column(String(8))
    # The option that was chosen for each question, by the question's identity.
    answers: Mapped[dict[str, int]] = mapped_column(JSON)
    finished_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)


class SyncLink(Base):
    """A church that this computer keeps the same as its online copy.

    These three tables never go into a backup. After a restore, SautiNexa must compare everything
    again, or it would undo the restore. The secret code is in a separate file.
    """

    __tablename__ = "sync_links"

    church_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    last_seq: Mapped[int] = mapped_column(default=0)  # how far we have read the online copy
    last_synced_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class SyncRow(Base):
    """A record as this computer and the online copy last agreed on it."""

    __tablename__ = "sync_rows"

    church_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(16), primary_key=True)
    record_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    # Empty when both know that it was deleted.
    data: Mapped[dict[str, Any] | None] = mapped_column(JSON(none_as_null=True))


class SyncConflict(Base):
    """Two computers wrote different words in the same place, and a person must choose."""

    __tablename__ = "sync_conflicts"
    __table_args__ = (UniqueConstraint("church_id", "kind", "record_id", "field"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    church_id: Mapped[uuid.UUID]
    kind: Mapped[str] = mapped_column(String(16))
    record_id: Mapped[str] = mapped_column(String(40))
    field: Mapped[str] = mapped_column(String(40))
    theirs: Mapped[Any] = mapped_column(JSON)
    device: Mapped[str] = mapped_column(String(120))  # the other computer
    found_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)


# Who may use this computer's SautiNexa. These tables belong to the computer, not to a church: they
# never go into a backup or online, and a restore keeps them. See app/access. A church is named by
# its identity only, because a restore can remove it for a while.


class User(Base):
    """A person who signs in with a password."""

    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("username"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    username: Mapped[str] = mapped_column(String(40))  # in small letters
    name: Mapped[str] = mapped_column(String(120))
    password: Mapped[str] = mapped_column(String(200))  # scrambled, see app/access/passwords.py
    owner: Mapped[bool] = mapped_column(default=False)  # may do everything, for every church
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)


class Membership(Base):
    """What a person may do in one church."""

    __tablename__ = "memberships"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'pastor', 'operator')", name="role_known"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    church_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    role: Mapped[str] = mapped_column(String(16))


class SignIn(Base):
    """One browser that is signed in: a person's, or a phone that was connected with a code."""

    __tablename__ = "sign_ins"
    __table_args__ = (
        UniqueConstraint("token_hash"),
        CheckConstraint("role IN ('remote', 'approver')", name="role_known"),
        CheckConstraint(
            "(user_id IS NULL) = (church_id IS NOT NULL AND role IS NOT NULL)", name="one_kind"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    token_hash: Mapped[str] = mapped_column(String(64))  # the token itself is only in the browser
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    # Only for a phone: the one church that it may control, and how much.
    church_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    role: Mapped[str | None] = mapped_column(String(16))
    name: Mapped[str] = mapped_column(String(120))  # whose phone, or which browser
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
    last_used_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime)


class AccessEvent(Base):
    """What happened with accounts, phones and backups, and who did it."""

    __tablename__ = "access_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
    who: Mapped[str] = mapped_column(String(120))
    what: Mapped[str] = mapped_column(String(300))


class LocalSetting(Base):
    __tablename__ = "local_settings"

    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[str] = mapped_column(String(200))


class SermonDraft(Base):
    """A sermon that a pastor is preparing. Only its writer may read it. It belongs to the person,
    so it is kept like an account: never in a backup or online, because those can be read by
    whoever holds the file."""

    __tablename__ = "sermon_drafts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    church_id: Mapped[uuid.UUID]
    title: Mapped[str] = mapped_column(String(160), default="")
    preach_on: Mapped[date | None]
    message: Mapped[str] = mapped_column(Text, default="")  # the sermon in one or two sentences
    passages: Mapped[list[str]] = mapped_column(JSON, default=list)  # such as "John 3:16"
    points: Mapped[list[str]] = mapped_column(JSON, default=list)
    body: Mapped[str] = mapped_column(Text, default="")
    application: Mapped[str] = mapped_column(Text, default="")
    prayer: Mapped[str] = mapped_column(Text, default="")
    private_notes: Mapped[str] = mapped_column(Text, default="")
    saves: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)


LOCAL_TABLES = tuple(
    model.__tablename__
    for model in (User, Membership, SignIn, AccessEvent, LocalSetting, SermonDraft)
)
