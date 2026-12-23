"""Makes this computer and the online copy the same, and keeps them so.

There is no list of changes to send. SautiNexa compares its records with what both sides last agreed
on, so nothing is missed when the internet is gone, the program is closed, or a backup is restored.
"""

import json
import logging
import os
import platform
import sqlite3
import threading
import time
import uuid
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from sqlalchemy import Engine, delete, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.backup import BackupError, database_file, make_backup
from app.cloud.merge import merge
from app.cloud.records import BY_NAME, Writer, plain, read_all, with_picture, without_picture
from app.cloud.store import (
    Change,
    CloudError,
    Offline,
    OnlineCopy,
    connect,
    open_copy,
    prepare,
    read_code,
    read_owner_address,
)
from app.config import Settings
from app.models import (
    Church,
    SermonRecord,
    Service,
    SyncConflict,
    SyncLink,
    SyncRow,
    utc_now,
)
from app.presentation.stage import Stages

logger = logging.getLogger(__name__)
MISSING = object()

LOOK_EVERY = 10  # seconds between looks at whether there is something to do
AFTER_A_CHANGE = 120  # wait until the work has been quiet for this long
# Neon's free plan has a monthly limit on working hours, and each visit wakes it for five minutes.
CHECK_EVERY = 30 * 60
AFTER_A_PROBLEM = 5 * 60


@dataclass
class Counts:
    received: int = 0
    sent: int = 0
    design: bool = False  # the look of the slides changed


def sync_church(engine: Engine, church_id: uuid.UUID, code: str, device: str) -> Counts:
    """One visit to the online copy. If the internet drops, the next visit repeats what is left."""
    with open_copy(code) as online:
        with Session(engine) as session:
            # Reads and writes together, so words that are typed meanwhile wait a moment.
            session.execute(text("BEGIN IMMEDIATE"))
            link = session.get(SyncLink, church_id)
            if link is None:
                raise CloudError("Cloud sync was turned off on this computer.")
            if online.last_seq < link.last_seq:
                raise CloudError(
                    "The online copy is older than before. Disconnect, and connect again."
                )
            changes = online.changes(link.last_seq)
            counts, to_send = compare(session, church_id, changes, device)
            link.last_seq = online.last_seq
            session.commit()
        online.save(to_send)
        sent_seq = online.last_seq
    # Only now is it certain that the online copy has them.
    with Session(engine) as session:
        session.execute(text("BEGIN IMMEDIATE"))
        link = session.get(SyncLink, church_id)
        if link is not None:
            link.last_seq, link.last_synced_at = sent_seq, utc_now()
            agree(
                session,
                church_id,
                {(c.kind, c.id): without_picture(c.kind, c.data) for c in to_send},
            )
        session.commit()
    counts.sent = len(to_send)
    return counts


def compare(
    session: Session, church_id: uuid.UUID, changes: list[Change], device: str
) -> tuple[Counts, list[Change]]:
    """Writes what is new online into this computer, and returns what must be sent."""
    here = read_all(session, church_id)
    query = select(SyncRow.kind, SyncRow.record_id, SyncRow.data)
    agreed = {
        (kind, record_id): data
        for kind, record_id, data in session.execute(query.where(SyncRow.church_id == church_id))
    }
    asking: dict[tuple[str, str], dict[str, SyncConflict]] = {}
    for one in session.scalars(select(SyncConflict).where(SyncConflict.church_id == church_id)):
        asking.setdefault((one.kind, one.record_id), {})[one.field] = one
    # A newer SautiNexa may keep kinds of records that this one does not know.
    online = {(c.kind, c.id): c for c in changes if c.kind in BY_NAME}

    to_write, to_send, settled = {}, {}, {}
    for key in here.keys() | agreed.keys() | online.keys():
        kind, record_id = key
        base = agreed.get(key, MISSING)
        ours = here.get(key)
        open_fields = asking.get(key, {})
        same_now = [name for name, one in open_fields.items() if ours and ours[name] == one.theirs]
        forget(session, [open_fields.pop(name) for name in same_now])
        sendable = ours
        if ours is not None and open_fields and base is not MISSING and base is not None:
            # What a person must still decide is not sent.
            sendable = {**ours, **{name: base[name] for name in open_fields}}
        changed_here = sendable != base if base is not MISSING else ours is not None

        if key not in online:
            if changed_here:
                to_send[key] = sendable
            continue
        full = online[key].data
        theirs = without_picture(kind, full)
        settled[key] = theirs
        if ours == theirs:
            forget(session, open_fields.values())
            continue
        if not changed_here and not open_fields:
            to_write[key] = full
            continue

        merged = merge(kind, None if base is MISSING else base, ours, full, frozenset(open_fields))
        if without_picture(kind, merged.here) != ours:
            to_write[key] = merged.here
        if without_picture(kind, merged.online) != theirs:
            to_send[key] = without_picture(kind, merged.online)
        forget(session, [one for name, one in open_fields.items() if name not in merged.ask])
        for name, value in merged.ask.items():
            one = open_fields.get(name) or SyncConflict(
                church_id=church_id, kind=kind, record_id=record_id, field=name
            )
            one.theirs, one.device = value, online[key].device
            session.add(one)

    Writer(session, church_id, here).write(to_write)
    agree(session, church_id, settled)
    return (
        Counts(
            received=len(to_write), design=any(kind in ("style", "image") for kind, _ in to_write)
        ),
        [
            Change(
                kind,
                record_id,
                with_picture(session, church_id, record_id, data)
                if kind == "image" and data is not None
                else data,
                device,
            )
            for (kind, record_id), data in to_send.items()
        ],
    )


def forget(session: Session, conflicts: Any) -> None:
    for one in conflicts:
        session.delete(one)


def agree(session: Session, church_id: uuid.UUID, records: dict[tuple[str, str], Any]) -> None:
    if not records:
        return
    rows = [
        {"church_id": church_id, "kind": kind, "record_id": record_id, "data": data}
        for (kind, record_id), data in records.items()
    ]
    insert_or_replace = SyncRow.__table__.insert().prefix_with("OR REPLACE")
    session.execute(insert_or_replace, rows)


class Codes:
    """The connection codes, in a file of their own, so that they never get into a backup."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> dict[str, str]:
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            logger.exception("The connection codes could not be read")
            return {}

    def get(self, church_id: uuid.UUID) -> str | None:
        return self.read().get(str(church_id))

    def put(self, church_id: uuid.UUID, code: str | None) -> None:
        codes = self.read()
        codes.pop(str(church_id), None)
        if code:
            codes[str(church_id)] = code
        self._path.parent.mkdir(parents=True, exist_ok=True)
        new = self._path.with_suffix(".new")
        with os.fdopen(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as file:
            json.dump(codes, file, indent=2)
        new.replace(self._path)


@dataclass
class Progress:
    running: bool = False
    message: str = ""
    good: bool | None = None
    received: int = 0  # since SautiNexa started, so that the dashboard can offer to show them
    due: float = 0.0  # when to visit next, on the computer's own clock


@dataclass(frozen=True)
class Question:
    """Words that two computers wrote differently."""

    id: uuid.UUID
    field: str
    service: str  # empty for the church itself
    mine: Any
    theirs: Any
    device: str


class CloudSync:
    def __init__(
        self,
        engine: Engine,
        settings: Settings,
        stages: Stages,
        listening_lock: threading.Lock,
        device: str | None = None,
    ) -> None:
        self._engine = engine
        self._settings = settings
        self._stages = stages
        self._listening_lock = listening_lock
        self._device = (device or platform.node() or "Another computer")[:120]
        self.codes = Codes(database_file(settings).parent / "cloud-connections.json")
        self._progress: dict[uuid.UUID, Progress] = {}
        self._one_at_a_time = threading.RLock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # What the operator can do

    def state(self, church_id: uuid.UUID) -> Literal["off", "paused", "on"]:
        """Paused means that a backup was restored, so the person must connect again."""
        if not self.codes.get(church_id):
            return "off"
        with Session(self._engine) as session:
            return "on" if session.get(SyncLink, church_id) else "paused"

    def progress(self, church_id: uuid.UUID) -> Progress:
        return self._progress.setdefault(church_id, Progress())

    def last_synced_at(self, church_id: uuid.UUID) -> Any:
        with Session(self._engine) as session:
            link = session.get(SyncLink, church_id)
            return link and link.last_synced_at

    def set_up(self, church_id: uuid.UUID, owner_address: str, replace: bool) -> None:
        """Puts a church online for the first time, or gives it a new code."""
        with self._one_at_a_time:
            code = prepare(read_owner_address(owner_address), church_id, replace)
            self._connect(church_id, code)

    def join(self, code: str) -> uuid.UUID:
        """Brings a church from the online copy to this computer."""
        church_id, address = read_code(code)
        with self._one_at_a_time:
            with connect(address) as database:
                found = OnlineCopy(database, church_id).changes(0)
            church = next((c.data for c in found if c.kind == "church" and c.data), None)
            if church is None:
                raise CloudError(
                    "The online copy is still empty. On the first computer, press Sync now, and "
                    "then try again here."
                )
            self._make_room(church_id, church["name"])
            self._connect(church_id, "".join(code.split()))
        return church_id

    def _make_room(self, church_id: uuid.UUID, name: str) -> None:
        """A new computer may have the church already, typed by hand, with another identity."""
        with Session(self._engine) as session:
            same = session.scalar(select(Church).where(Church.name == name, Church.id != church_id))
            if same is None:
                return
            if session.scalar(select(Service.id).where(Service.church_id == same.id).limit(1)):
                raise CloudError(
                    f"This computer already has its own {name}, with services in it. SautiNexa "
                    "cannot join the two, so nothing was changed."
                )
            session.delete(same)
            session.commit()

    def _connect(self, church_id: uuid.UUID, code: str) -> None:
        try:
            # The first visit can change many records, so there is a way back.
            make_backup(self._settings, "before-sync")
        except BackupError as error:
            raise CloudError(f"Nothing was connected, because {error}") from error
        self._forget(church_id)
        self.codes.put(church_id, code)
        with Session(self._engine) as session:
            session.add(SyncLink(church_id=church_id))
            session.commit()
        self.sync(church_id)

    def resume(self, church_id: uuid.UUID) -> None:
        with self._one_at_a_time:
            code = self.codes.get(church_id)
            if not code:
                raise CloudError("This church is not connected.")
            self._connect(church_id, code)

    def disconnect(self, church_id: uuid.UUID) -> None:
        """Both copies stay as they are."""
        with self._one_at_a_time:
            self._forget(church_id)
            self.codes.put(church_id, None)
            self._progress.pop(church_id, None)

    def delete_online_copy(self, church_id: uuid.UUID) -> None:
        with self._one_at_a_time:
            code = self.codes.get(church_id)
            if not code:
                raise CloudError("This church is not connected.")
            with open_copy(code) as online:
                online.delete()
            self.disconnect(church_id)

    def _forget(self, church_id: uuid.UUID) -> None:
        with Session(self._engine) as session:
            for table in (SyncLink, SyncRow, SyncConflict):
                session.execute(delete(table).where(table.church_id == church_id))
            session.commit()

    def sync(self, church_id: uuid.UUID) -> None:
        """Visits the online copy now. How it went is in the progress."""
        with self._one_at_a_time:
            progress, code = self.progress(church_id), self.codes.get(church_id)
            if not code:
                raise CloudError("This church is not connected.")
            progress.running = True
            try:
                counts = sync_church(self._engine, church_id, code, self._device)
                progress.received += counts.received
                progress.message = describe(counts)
                progress.good = True
                progress.due = time.monotonic() + CHECK_EVERY
                if counts.design:
                    self._stages.restyle()
            except Offline as error:
                progress.message = f"{error} Your changes wait on this computer and are sent later."
                progress.good = False
                progress.due = time.monotonic() + AFTER_A_PROBLEM
            except (CloudError, SQLAlchemyError) as error:
                if not isinstance(error, CloudError):
                    logger.exception("Cloud sync failed")
                    error = CloudError(
                        "The records could not be compared. The details are in the PowerShell "
                        "window. Nothing was lost."
                    )
                progress.message, progress.good = str(error), False
                progress.due = time.monotonic() + CHECK_EVERY
            finally:
                progress.running = False

    # Questions for a person

    def questions(self, church_id: uuid.UUID) -> list[Question]:
        with Session(self._engine) as session:
            query = select(SyncConflict).where(SyncConflict.church_id == church_id)
            found = []
            for one in session.scalars(query.order_by(SyncConflict.found_at, SyncConflict.field)):
                row = self._row(session, one)
                if row is None:
                    continue
                service = "" if one.kind == "church" else session.get_one(Service, row.service_id)
                found.append(
                    Question(
                        one.id,
                        one.field,
                        service and service.name,
                        plain(getattr(row, one.field)),
                        one.theirs,
                        one.device,
                    )
                )
            return found

    def answer(self, church_id: uuid.UUID, question: uuid.UUID, keep: str) -> None:
        with self._one_at_a_time:
            with Session(self._engine) as session:
                one = session.get(SyncConflict, question)
                if one is None or one.church_id != church_id:
                    raise CloudError("This question was already answered.")
                row = self._row(session, one)
                if keep == "theirs" and row is not None:
                    setattr(row, one.field, one.theirs)
                # With "mine", the words here now differ from what was agreed, so they are sent.
                session.delete(one)
                try:
                    session.commit()
                except SQLAlchemyError as error:
                    raise CloudError("These words cannot be used on this computer.") from error
            self.progress(church_id).due = 0.0

    @staticmethod
    def _row(session: Session, one: SyncConflict) -> Church | SermonRecord | None:
        return session.get(BY_NAME[one.kind].model, uuid.UUID(one.record_id))

    # By itself

    @contextmanager
    def held(self) -> Iterator[None]:
        """Keeps sync away while the whole database is replaced."""
        with self._one_at_a_time:
            yield

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="cloud-sync", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)

    def _run(self) -> None:
        with closing(sqlite3.connect(database_file(self._settings))) as watcher:
            seen = None
            while not self._stop.is_set():
                try:
                    seen = self._look(watcher, seen)
                except Exception:
                    logger.exception("Cloud sync will try again")
                self._stop.wait(LOOK_EVERY)

    def _look(self, watcher: sqlite3.Connection, seen: int | None) -> int | None:
        """Visits the churches that need it. "seen" shows whether anybody worked since last time."""

        def version() -> int:
            # Goes up whenever anything else writes to the database.
            return watcher.execute("PRAGMA data_version").fetchone()[0]

        connected = self._connected()
        if not connected:
            return None
        now = version()
        if seen is not None and now != seen:
            for church_id in connected:
                progress = self.progress(church_id)
                if progress.good is not False:
                    progress.due = min(progress.due, time.monotonic() + AFTER_A_CHANGE)
        visited = self.visit_what_is_due(connected)
        return version() if visited else now  # what sync wrote is not somebody's work

    def _connected(self) -> list[uuid.UUID]:
        codes = self.codes.read()
        if not codes:
            return []
        with Session(self._engine) as session:
            return [
                link for link in session.scalars(select(SyncLink.church_id)) if str(link) in codes
            ]

    def visit_what_is_due(self, connected: list[uuid.UUID]) -> bool:
        visited = False
        for church_id in connected:
            # Comparing takes some of the processor, which a service needs.
            if self._listening_lock.locked() or self._stop.is_set():
                break
            if self.progress(church_id).due <= time.monotonic():
                self.sync(church_id)
                visited = True
        return visited


def describe(counts: Counts) -> str:
    def records(number: int) -> str:
        return f"{number:,} record" if number == 1 else f"{number:,} records"

    if not counts.received and not counts.sent:
        return "Everything was already the same."
    return f"Sent {records(counts.sent)} and received {records(counts.received)}."
