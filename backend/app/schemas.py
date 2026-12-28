"""The shape of the data that the API accepts and returns."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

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


class ChurchChange(BaseModel):
    name: Name
    location: Name | None = None


class CampusWrite(BaseModel):
    name: Name
    location: Name | None = None


class CampusRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    location: str | None


class ServiceCreate(BaseModel):
    name: Name
    starts_at: AwareDatetime
    campus_id: uuid.UUID | None = None


class ServiceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    church_id: uuid.UUID
    campus_id: uuid.UUID | None
    name: str
    starts_at: datetime
    created_at: datetime


class ShengWord(BaseModel):
    word: str
    sw: str
    en: str


class TranscriptLine(BaseModel):
    id: uuid.UUID
    spoken_at: datetime
    language: str
    language_confidence: float | None
    text: str
    heard: str | None  # what SautiNexa first wrote, when a person corrected it
    sheng: list[ShengWord] = []  # only when the operator chose to listen for Sheng


class LineChange(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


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
    both_languages: bool | None = None


def trimmed(most: int, least: int = 0) -> type[str]:
    return Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=least, max_length=most)
    ]


class RecordChange(BaseModel):
    """What a person can write about a sermon. Leave a part out to keep it as it is."""

    title: trimmed(160) = ""
    preacher: trimmed(120) = ""
    summary: trimmed(20_000) = ""
    topics: Annotated[list[trimmed(60, 1)], Field(max_length=20)] = []
    key_points: Annotated[list[trimmed(500, 1)], Field(max_length=20)] = []


class KeyPoint(BaseModel):
    text: str
    word_for_word: bool  # the transcript has exactly these words


class PassageRead(BaseModel):
    label: str
    language: str
    translation: str
    verses: list[VerseRead]
    projected: bool


class RecordRead(BaseModel):
    title: str
    preacher: str
    summary: str
    topics: list[str]
    key_points: list[KeyPoint]
    passages: list[PassageRead]
    lines: int  # how long the transcript is


class RecordSuggestions(BaseModel):
    lines: int  # how long the transcript is now
    topics: list[str]
    key_points: list[str]


class MatchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    where: str
    text: str
    spoken_at: datetime | None


class SermonRead(BaseModel):
    """One sermon in the list, with the first places where the words were found."""

    service: ServiceRead
    title: str
    preacher: str
    topics: list[str]
    lines: int
    matches: list[MatchRead]
    more: int  # matches that are not listed


class SpeechStatus(BaseModel):
    """Which languages have their models installed."""

    auto: bool
    en: bool
    sw: bool
    sheng: bool


class BackupRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    kind: Literal["manual", "auto", "before-restore", "before-sync", "added"]
    made_at: datetime
    size: int  # bytes
    app_version: str
    churches: int
    services: int
    lines: int


class BackupList(BaseModel):
    folder: str
    backups: list[BackupRead]


class ModelRead(BaseModel):
    name: str
    description: str
    licence: str
    download_size: int  # bytes
    installed: bool
    removable: bool
    # What is happening to it now. A percentage only while downloading.
    task: Literal["waiting", "downloading", "checking"] | None
    percent: int | None
    message: str  # how the last task ended
    good: bool | None  # empty until a task has ended


class ModelList(BaseModel):
    models: list[ModelRead]
    free_space: int
    old_files: int  # bytes used by models that nothing needs now


class CloudSetUp(BaseModel):
    address: Annotated[str, StringConstraints(max_length=2000)]  # used once, and never saved
    # The church knows that its records will be kept in another country.
    agreed: Literal[True]
    replace: bool = False


class CloudJoin(BaseModel):
    code: Annotated[str, StringConstraints(max_length=4000)]


class CloudCode(BaseModel):
    code: str


class CloudAnswer(BaseModel):
    keep: Literal["mine", "theirs"]


class QuestionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    field: str
    service: str
    mine: str | list[str] | None
    theirs: str | list[str] | None
    device: str


class CloudRead(BaseModel):
    state: Literal["off", "paused", "on"]
    running: bool
    message: str
    good: bool | None
    received: int
    last_synced_at: datetime | None
    questions: list[QuestionRead]


class DatabaseHealth(BaseModel):
    connected: bool
    up_to_date: bool
    revision: str | None


class Health(BaseModel):
    status: Literal["ok", "error"]
    version: str
    database: DatabaseHealth


# Letters that are easy to type on any phone. Saved in small letters.
Username = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        pattern=r"^[A-Za-z0-9._-]+$",
        min_length=3,
        max_length=40,
    ),
]
NewPassword = Annotated[str, StringConstraints(min_length=10, max_length=200)]
TypedPassword = Annotated[str, StringConstraints(min_length=1, max_length=200)]
Role = Literal["admin", "pastor", "operator"]


class SessionRead(BaseModel):
    """Who uses this browser, and what they may do in each church."""

    sign_in_on: bool
    away: bool  # the page came over the Wi-Fi
    signed_in: bool
    name: str
    username: str | None
    owner: bool
    churches: dict[uuid.UUID, Literal["remote", "approver", "operator", "pastor", "admin"]]


class SignInRequest(BaseModel):
    username: Annotated[str, StringConstraints(max_length=40)]
    password: TypedPassword


class OwnerCreate(BaseModel):
    name: Name
    username: Username
    password: NewPassword


class PasswordChange(BaseModel):
    current: TypedPassword
    new: NewPassword


class PersonCreate(BaseModel):
    name: Name
    username: Username
    password: NewPassword | None = None
    role: Role


class PersonChange(BaseModel):
    role: Role | None = None
    password: NewPassword | None = None


class PersonRead(BaseModel):
    id: uuid.UUID
    name: str
    username: str
    role: Literal["owner", "admin", "pastor", "operator"]
    you: bool
    can_set_password: bool


class PhoneInvite(BaseModel):
    name: Name
    role: Literal["remote", "approver"]


class PhoneLink(BaseModel):
    address: str
    square: str  # a picture to scan


class PhoneCode(BaseModel):
    code: str
    expires_at: datetime
    # One for each network that this computer is on. The likeliest is first.
    links: list[PhoneLink]


class PhoneUse(BaseModel):
    code: Annotated[str, StringConstraints(max_length=40)]


class PhoneRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    role: str
    created_at: datetime


class NetworkChange(BaseModel):
    on: bool


class NetworkRead(BaseModel):
    on: bool
    problem: str
    addresses: list[str]


class AccessEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    at: datetime
    who: str
    what: str


class ReadingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    title: str
    language: str | None  # empty when the text uses both
    text: str


class VoiceTestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    made_at: datetime
    app_version: str
    reading: str
    language: str
    microphone: str
    total: int
    mistakes: int
    wrong_passages: int
    typical_delay_ms: int | None


class VoiceTests(BaseModel):
    readings: list[ReadingRead]
    results: list[VoiceTestRead]


class ServiceCheckChange(BaseModel):
    """What a person counted. Empty means not counted."""

    missed: Annotated[int, Field(ge=0, le=999)] | None = None
    wrong_on_screen: Annotated[int, Field(ge=0, le=999)] | None = None


class ResultRow(BaseModel):
    label: str
    value: str
    note: str = ""


class ServiceResults(ServiceCheckChange):
    rows: list[ResultRow]


LessonLines = Annotated[list[trimmed(500, 1)], Field(max_length=20)]


class LessonChange(BaseModel):
    """Only the parts that are sent are changed."""

    title: trimmed(160) = ""
    objectives: LessonLines = []
    points: LessonLines = []
    activities: LessonLines = []
    discussion: LessonLines = []


class QuestionText(BaseModel):
    question: str
    quote: str  # a Bible verse, or empty in a teacher's own question
    options: list[str]


class AnswerText(QuestionText):
    explanation: str  # the whole verse, or the teacher's words
    reference: str  # empty in a teacher's own question
    bible: str


class LessonQuestion(BaseModel):
    id: str
    kind: Literal["gap", "reference", "true_false", "written"]
    answer: int
    texts: dict[Literal["en", "sw"], AnswerText]


class QuestionWrite(BaseModel):
    """A question in the teacher's own words. It is kept in the language that they chose."""

    language: Literal["en", "sw"]
    question: trimmed(300, 1)
    options: Annotated[list[trimmed(120, 1)], Field(min_length=2, max_length=4)]
    answer: Annotated[int, Field(ge=0, le=3)]
    explanation: trimmed(500) = ""


class LessonPassage(BaseModel):
    labels: dict[Literal["en", "sw"], str]
    texts: dict[Literal["en", "sw"], str]


class LessonRead(BaseModel):
    title: str
    objectives: list[str]
    points: list[KeyPoint]
    activities: list[str]
    discussion: list[str]
    passages: list[LessonPassage]
    questions: list[LessonQuestion]
    approved_at: datetime | None
    approved_by: str
    learners: int
    # What the Bibles in this lesson ask to be shown with their text.
    licences: list[str]


class QuizQuestion(BaseModel):
    """What a learner sees. It does not say which answer is right."""

    id: str
    texts: dict[Literal["en", "sw"], QuestionText]


class QuizRead(BaseModel):
    title: str
    questions: list[QuizQuestion]


class QuizAnswers(BaseModel):
    nickname: trimmed(30, 1)
    language: Literal["en", "sw"]
    answers: Annotated[dict[str, int], Field(max_length=60)]


class QuizResult(BaseModel):
    """After the lesson, a learner sees the right answers. Before it, they would spoil the quiz."""

    right: int | None
    total: int
    questions: list[LessonQuestion]


class LearnerRead(BaseModel):
    id: uuid.UUID
    nickname: str
    before: int | None  # right answers. Empty until they finish
    after: int | None


class QuestionScore(BaseModel):
    """Only learners who did both quizzes are counted, so the two numbers can be compared."""

    id: str
    before: int
    after: int


class LearnersRead(BaseModel):
    total: int  # questions in the quiz
    learners: list[LearnerRead]
    both: int  # learners who did both quizzes
    questions: list[QuestionScore]


# The Pastor's Desk


class SermonDraftChange(BaseModel):
    """Only the parts that are sent are changed."""

    saves: int  # which version the pastor was reading, so that two windows cannot undo each other
    title: trimmed(160) = ""
    preach_on: date | None = None
    message: trimmed(1_000) = ""
    passages: Annotated[list[PassageText], Field(max_length=20)] = []
    points: LessonLines = []
    body: trimmed(60_000) = ""
    application: trimmed(20_000) = ""
    prayer: trimmed(20_000) = ""
    private_notes: trimmed(20_000) = ""


class SermonDraftLine(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    preach_on: date | None
    updated_at: datetime


class SermonDraftRead(SermonDraftLine):
    saves: int
    message: str
    passages: list[str]
    points: list[str]
    body: str
    application: str
    prayer: str
    private_notes: str


class StudyText(BaseModel):
    """One passage in one Bible, word for word."""

    label: str
    translation: str
    name: str
    language: str
    verses: list[VerseRead]


class StudyPassage(BaseModel):
    passage: str  # how it is kept, such as "John 3:16"
    texts: list[StudyText]


class SendPassages(BaseModel):
    service_id: uuid.UUID
    language: Literal["en", "sw"]


class SentPassages(BaseModel):
    sent: int
    already_there: int
