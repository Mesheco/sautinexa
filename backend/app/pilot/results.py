"""How SautiNexa did in one service, as short rows that a person can read or send on.

They hold numbers only, never words from the sermon. Small counts are shown as "9 of 10" and not
as percentages, because a percentage of ten passages looks more exact than it is.
"""

import math
import statistics
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AudioSession,
    ListeningMeasurement,
    ScriptureDetection,
    ServiceCheck,
    TranscriptSegment,
)
from app.schemas import ResultRow
from app.scripture.parser import Reference
from app.sermons.record import used_passages


def seconds(milliseconds: float) -> str:
    return f"{milliseconds / 1000:.1f} seconds"


def duration(listened: float) -> str:
    minutes = round(listened / 60)
    return "1 minute" if minutes == 1 else f"{minutes} minutes"


def slow(delays: list[int]) -> int:
    """19 of 20 were at least this quick."""
    return sorted(delays)[math.ceil(0.95 * len(delays)) - 1]


def understood_well(one: ScriptureDetection) -> bool:
    """True when nobody had to correct the passage."""
    last = one.last_verse
    if one.found_by == "quotation":
        last = None  # it grows by itself while a passage is read aloud
    return Reference(one.book, one.chapter, one.first_verse, last).label() == one.first_understood


def service_rows(session: Session, service_id: uuid.UUID, check: ServiceCheck) -> list[ResultRow]:
    return [
        *speed_rows(session, service_id),
        *line_rows(session, service_id),
        *passage_rows(session, service_id, check),
    ]


def speed_rows(session: Session, service_id: uuid.UUID) -> list[ResultRow]:
    measured = session.scalars(
        select(ListeningMeasurement)
        .join(AudioSession, AudioSession.id == ListeningMeasurement.audio_session_id)
        .where(AudioSession.service_id == service_id)
        .order_by(AudioSession.started_at)
    ).all()
    if not measured:
        return []
    delays = [delay for one in measured for delay in one.delays_ms]
    listened = sum(one.audio_seconds for one in measured)
    cpu = sum(one.cpu_percent * one.audio_seconds for one in measured) / max(1, listened)
    last = measured[-1]
    return [
        ResultRow(label="Listened for", value=duration(listened)),
        ResultRow(
            label="Words and verses ready after",
            value=f"{seconds(statistics.median(delays))} usually",
            note=f"19 of 20 within {seconds(slow(delays))}, the slowest {seconds(max(delays))}. "
            "Counted from the end of a piece of speech, with the pause that ends it.",
        ),
        ResultRow(
            label="Processor used",
            value=f"{cpu:.0f}%",
            note=f"On average, of {last.cores} processor parts. Without the browser.",
        ),
        ResultRow(
            label="Memory used",
            value=f"{max(one.memory_mb for one in measured) / 1024:.1f} GB",
            note=f"The most at any moment. This computer has {last.computer_memory_mb / 1024:.1f} "
            "GB. Without the browser.",
        ),
    ]


def line_rows(session: Session, service_id: uuid.UUID) -> list[ResultRow]:
    lines, corrected = session.execute(
        select(func.count(), func.count(TranscriptSegment.heard))
        .join(AudioSession, AudioSession.id == TranscriptSegment.audio_session_id)
        .where(AudioSession.service_id == service_id)
    ).one()
    if not lines:
        return []
    return [ResultRow(label="Transcript lines corrected", value=f"{corrected} of {lines}")]


def passage_rows(session: Session, service_id: uuid.UUID, check: ServiceCheck) -> list[ResultRow]:
    every = session.scalars(
        select(ScriptureDetection).where(ScriptureDetection.service_id == service_id)
    ).all()
    heard = [one for one in every if one.found_by != "operator"]
    typed = sum(one.found_by == "operator" and one.status == "approved" for one in every)
    approved = [one for one in heard if one.status == "approved"]
    right = sum(understood_well(one) for one in approved)
    rejected = sum(one.status == "rejected" for one in heard)
    waiting = sum(one.status == "pending" for one in heard)
    decided = len(approved) + rejected
    rows = []
    if heard:
        parts = [f"{len(approved) - right} corrected", f"{rejected} rejected", f"{waiting} waiting"]
        rows.append(
            ResultRow(
                label="Detected passages that were right",
                value=f"{right} of {decided}" if decided else "None decided yet",
                note=f"{', '.join(parts)}. A passage counts as right when it was approved "
                "without a correction.",
            )
        )
    if check.missed is not None:
        rows.append(
            ResultRow(
                label="Spoken passages that were detected",
                value=f"{right} of {len(approved) + check.missed}",
                note="Uses the number of missed passages that you counted.",
            )
        )
    if typed:
        rows.append(ResultRow(label="Passages typed by hand", value=str(typed)))
    projected = sum(one.projected for one in used_passages(session, service_id))
    if projected:
        rows.append(ResultRow(label="Passages projected", value=str(projected)))
    if check.wrong_on_screen is not None:
        rows.append(
            ResultRow(
                label="Wrong passages on the projector",
                value=str(check.wrong_on_screen),
                note="Counted by you.",
            )
        )
    return rows
