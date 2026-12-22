"""The shape of the data that the API accepts and returns."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class ChurchCreate(BaseModel):
    name: Name
    location: Name | None = None


class ChurchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    location: str | None
    created_at: datetime


class ServiceCreate(BaseModel):
    name: Name
    starts_at: AwareDatetime


class ServiceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    church_id: uuid.UUID
    name: str
    starts_at: datetime
    created_at: datetime


class TranscriptLine(BaseModel):
    id: uuid.UUID
    spoken_at: datetime
    language: str
    language_confidence: float | None
    text: str


class SpeechStatus(BaseModel):
    """Which languages have their models installed."""

    auto: bool
    en: bool
    sw: bool


class DatabaseHealth(BaseModel):
    connected: bool
    up_to_date: bool
    revision: str | None


class Health(BaseModel):
    status: Literal["ok", "error"]
    version: str
    database: DatabaseHealth
