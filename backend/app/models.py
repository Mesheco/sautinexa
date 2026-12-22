"""Database tables. After changing this file, create a migration (see README)."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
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
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
