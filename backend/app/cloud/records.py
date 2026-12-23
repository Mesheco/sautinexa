"""Reads and writes the records of one church, in the form that the online copy keeps."""

import base64
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import Select, Uuid, delete, insert, inspect, select, update
from sqlalchemy.orm import Session

from app.cloud.merge import Data
from app.cloud.store import CloudError
from app.models import (
    AudioSession,
    Base,
    BibleTranslation,
    Campus,
    Church,
    ChurchImage,
    ChurchStyle,
    ProjectedSlide,
    ScriptureDetection,
    SermonRecord,
    Service,
    TranscriptSegment,
    UtcDateTime,
)

Records = dict[tuple[str, str], Data]


@dataclass(frozen=True)
class Kind:
    name: str
    model: type[Base]
    key: str  # the column that identifies it inside the church
    belongs: Callable[[Select, uuid.UUID], Select]
    skip: tuple[str, ...] = ()


def of_service(model: Any) -> Callable[[Select, uuid.UUID], Select]:
    return lambda query, church_id: query.join(Service, Service.id == model.service_id).where(
        Service.church_id == church_id
    )


def of_church(model: Any) -> Callable[[Select, uuid.UUID], Select]:
    return lambda query, church_id: query.where(model.church_id == church_id)


# In an order that lets each record find the ones that it belongs to.
KINDS = (
    Kind("church", Church, "id", lambda query, church_id: query.where(Church.id == church_id)),
    Kind("campus", Campus, "id", of_church(Campus)),
    Kind("service", Service, "id", of_church(Service)),
    Kind("session", AudioSession, "id", of_service(AudioSession)),
    Kind(
        "line",
        TranscriptSegment,
        "id",
        lambda query, church_id: (
            query.join(AudioSession)
            .join(Service, Service.id == AudioSession.service_id)
            .where(Service.church_id == church_id)
        ),
    ),
    Kind("passage", ScriptureDetection, "id", of_service(ScriptureDetection)),
    Kind("slide", ProjectedSlide, "id", of_service(ProjectedSlide)),
    Kind("record", SermonRecord, "service_id", of_service(SermonRecord), ("updated_at",)),
    Kind("style", ChurchStyle, "church_id", of_church(ChurchStyle)),
    Kind("image", ChurchImage, "kind", of_church(ChurchImage), ("church_id", "data")),
)
BY_NAME = {kind.name: kind for kind in KINDS}


def columns(kind: Kind) -> list[Any]:
    return [
        column
        for column in inspect(kind.model).columns
        if column.key != kind.key and column.key not in kind.skip
    ]


def plain(value: Any) -> Any:
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, str):
        return value.replace("\0", "")  # PostgreSQL cannot keep this character
    return value


def read_all(session: Session, church_id: uuid.UUID) -> Records:
    """Everything this computer has for the church. Pictures come without their contents."""
    found: Records = {}
    for kind in KINDS:
        names = [column.key for column in columns(kind)]
        query = select(getattr(kind.model, kind.key), *(getattr(kind.model, n) for n in names))
        for key, *values in session.execute(kind.belongs(query, church_id)):
            data = {name: plain(value) for name, value in zip(names, values, strict=True)}
            found[kind.name, str(key)] = data
    return found


def with_picture(session: Session, church_id: uuid.UUID, record_id: str, data: Data) -> Data:
    """Adds the contents of a picture, which are read only when they must be sent."""
    image = session.get_one(ChurchImage, (church_id, record_id))
    return {**data, "data": base64.b64encode(image.data).decode()}


def without_picture(kind: str, data: Data | None) -> Data | None:
    if kind != "image" or data is None:
        return data
    return {name: value for name, value in data.items() if name != "data"}


class Writer:
    """Changes the records on this computer to match what was agreed."""

    def __init__(self, session: Session, church_id: uuid.UUID, have: Records) -> None:
        self._session = session
        self._church_id = church_id
        self._have = set(have)
        self._bibles = set(session.scalars(select(BibleTranslation.code)))

    def write(self, records: dict[tuple[str, str], Data | None]) -> None:
        for kind in KINDS:
            new = []
            # First the ones that are here, because a new name can make room for a new service.
            wanted = [key for key, data in records.items() if key[0] == kind.name and data]
            for name, record_id in sorted(wanted, key=lambda key: (key not in self._have, key)):
                data = records[name, record_id]
                row = self._to_row(kind, record_id, data)
                if (name, record_id) in self._have:
                    changed = update(kind.model).where(*self._where(kind, record_id))
                    self._session.execute(changed.values(row))
                elif kind.name == "service":
                    self._session.execute(insert(kind.model), row)  # the next one looks for it
                    self._have.add((name, record_id))
                else:
                    new.append(row)
                    self._have.add((name, record_id))
            if new:
                self._session.execute(insert(kind.model), new)
        for kind in reversed(KINDS):
            for (name, record_id), data in records.items():
                if name == kind.name and data is None and (name, record_id) in self._have:
                    where = self._where(kind, record_id)
                    self._session.execute(delete(kind.model).where(*where))
                    self._have.discard((name, record_id))

    def _identity(self, kind: Kind, record_id: str) -> dict[str, Any]:
        if kind.name == "image":
            return {"church_id": self._church_id, "kind": record_id}
        return {kind.key: uuid.UUID(record_id)}

    def _where(self, kind: Kind, record_id: str) -> list[Any]:
        identity = self._identity(kind, record_id)
        return [getattr(kind.model, name) == value for name, value in identity.items()]

    def _to_row(self, kind: Kind, record_id: str, data: Data) -> dict[str, Any]:
        row = self._identity(kind, record_id)
        for column in columns(kind):
            if column.key not in data and not column.nullable:
                raise CloudError("Another computer has a different SautiNexa. Update both.")
            value = data.get(column.key)
            if value is not None and isinstance(column.type, Uuid):
                value = uuid.UUID(value)
            elif value is not None and isinstance(column.type, UtcDateTime):
                value = datetime.fromisoformat(value)
            row[column.key] = value
        if kind.name in ("campus", "service") and row["church_id"] != self._church_id:
            raise CloudError("The online copy has a record of another church.")
        if kind.name == "service":
            row["name"] = self._free_name(row)
        if kind.name == "image" and "data" in data:
            row["data"] = base64.b64decode(data["data"])
        if row.get("translation", None) and row["translation"] not in self._bibles:
            raise CloudError(
                f"The other computer uses the Bible {row['translation']}, which is not on this "
                "one. Update SautiNexa on this computer."
            )
        # What it belongs to may have been deleted here meanwhile.
        for name, other in (
            ("campus_id", "campus"),
            ("segment_id", "line"),
            ("detection_id", "passage"),
        ):
            if row.get(name) and (other, str(row[name])) not in self._have:
                row[name] = None
        return row

    def _free_name(self, row: dict[str, Any]) -> str:
        """Two computers can each make "Sunday service" for the same time. Both are kept."""
        name, number = row["name"], 2
        while self._session.scalar(
            select(Service.id).where(
                Service.church_id == self._church_id,
                Service.starts_at == row["starts_at"],
                Service.name == name,
                Service.id != row["id"],
            )
        ):
            name, number = f"{row['name'][:114]} ({number})", number + 1
        return name
