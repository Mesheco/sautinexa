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
    english_bible: str | None
    kiswahili_bible: str | None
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


class BibleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    language: str
    licence: str
    source: str


class BibleChoice(BaseModel):
    """Which Bible to show for each language. Leave one out to keep it as it is."""

    english_bible: str | None = None
    kiswahili_bible: str | None = None


class VerseRead(BaseModel):
    number: int
    text: str


class DetectionRead(BaseModel):
    id: uuid.UUID
    spoken_at: datetime
    found_by: str
    heard: str
    language: str
    label: str  # such as "Warumi 8:28"
    certain: bool
    note: str
    alternatives: list[str]
    translation: str
    verses: list[VerseRead]
    status: str


PassageText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class DetectionCreate(BaseModel):
    passage: PassageText
    # Set when the passage was chosen from search results. Otherwise it is found from the words.
    language: Literal["en", "sw"] | None = None


class SearchResult(BaseModel):
    label: str
    language: str
    translation: str
    text: str


class DetectionUpdate(BaseModel):
    """Either a corrected passage, or a decision about the passage that the operator can see."""

    passage: PassageText | None = None
    status: Literal["pending", "approved", "rejected"] | None = None
    # The label and Bible on the operator's screen, so that nothing unseen can be approved.
    seen: str | None = None


class ScreenChange(BaseModel):
    action: Literal["next", "previous", "hide", "show", "clear"]
    # The version on the operator's screen, so that two quick presses cannot skip a slide unseen.
    version: int


class StyleChange(BaseModel):
    """How slides look. Leave one out to keep it as it is."""

    theme: Literal["night", "blue", "green", "wine", "paper", "picture"] | None = None
    font: Literal["clean", "classic", "round"] | None = None
    text_size: Literal["medium", "large", "extra"] | None = None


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
