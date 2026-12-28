"""People, phones, and the browsers in which they are signed in."""

import hashlib
import secrets
import threading
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.access.passwords import NOBODY, matches
from app.models import AccessEvent, Membership, SignIn, User, utc_now

Level = Literal["remote", "approver", "operator", "pastor", "admin", "owner"]
# Each may do everything that the ones before it may do.
LEVELS: tuple[Level, ...] = ("remote", "approver", "operator", "pastor", "admin", "owner")

# How long a browser stays signed in without being used.
STAYS_HERE = timedelta(days=30)
STAYS_AWAY = timedelta(days=1)  # a person's password was typed on another computer or a phone
STAYS_PHONE = timedelta(days=60)
KEPT_EVENTS = 500


class AccessError(Exception):
    """A refusal, explained for the person."""


class TooManyTries(AccessError):
    pass


@dataclass(frozen=True)
class Visitor:
    """Who is asking, and what they may do in each church."""

    away: bool  # over the Wi-Fi, not on this computer
    sign_in_on: bool = True
    sign_in_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    username: str | None = None
    name: str = ""
    owner: bool = False
    churches: dict[uuid.UUID, Level] = field(default_factory=dict)

    @property
    def known(self) -> bool:
        return self.owner or self.sign_in_id is not None

    def may(self, need: Level, church_id: uuid.UUID | None = None) -> bool:
        """Without a church: may they do this in any church?"""
        if self.owner:
            return True
        if church_id is not None:
            levels = [self.churches[church_id]] if church_id in self.churches else []
        else:
            levels = list(self.churches.values())
        return any(LEVELS.index(level) >= LEVELS.index(need) for level in levels)


def fingerprint(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def sign_in_on(session: Session) -> bool:
    """Until the owner makes an account, SautiNexa works only on its own computer, as before."""
    return session.scalar(select(User.id).limit(1)) is not None


def find_visitor(session: Session, token: str | None, away: bool) -> Visitor:
    if not sign_in_on(session):
        return Visitor(away=away, sign_in_on=False, owner=not away)
    found = token and session.scalar(select(SignIn).where(SignIn.token_hash == fingerprint(token)))
    now = utc_now()
    if not found or found.expires_at <= now:
        return Visitor(away=away)
    # Rarely, because cloud sync takes every change in the database for work, and looks online.
    if now - found.last_used_at > timedelta(hours=12):
        found.expires_at = now + (found.expires_at - found.last_used_at)
        found.last_used_at = now
        session.commit()
    if found.user_id is None:
        return Visitor(
            away=away,
            sign_in_id=found.id,
            name=found.name,
            churches={found.church_id: found.role},
        )
    user = session.get_one(User, found.user_id)
    memberships = session.scalars(select(Membership).where(Membership.user_id == user.id))
    return Visitor(
        away=away,
        sign_in_id=found.id,
        user_id=user.id,
        username=user.username,
        name=user.name,
        owner=user.owner,
        churches={one.church_id: one.role for one in memberships},
    )


def start(session: Session, stays: timedelta, **who: object) -> str:
    """Signs a browser in. Only the browser gets the token. Here we keep its fingerprint."""
    token = secrets.token_urlsafe(32)
    now = utc_now()
    session.execute(delete(SignIn).where(SignIn.expires_at <= now))
    session.add(SignIn(token_hash=fingerprint(token), expires_at=now + stays, **who))
    return token


def check_password(session: Session, username: str, password: str) -> User | None:
    user = session.scalar(select(User).where(User.username == username.strip().lower()))
    good = matches(password, user.password if user else NOBODY)
    return user if user and good else None


def end_sign_ins(session: Session, user_id: uuid.UUID, keep: uuid.UUID | None = None) -> None:
    query = delete(SignIn).where(SignIn.user_id == user_id)
    session.execute(query.where(SignIn.id != keep) if keep else query)


def note(session: Session, who: str, what: str) -> None:
    session.add(AccessEvent(who=(who or "Somebody at this computer")[:120], what=what[:300]))
    session.flush()
    newest = session.scalar(select(func.max(AccessEvent.id))) or 0
    session.execute(delete(AccessEvent).where(AccessEvent.id <= newest - KEPT_EVENTS))


class Tries:
    """Slows down guessing. Tries at this computer and over the Wi-Fi are counted apart, so that
    nobody outside can keep the operator from signing in."""

    MOST, WITHIN = 8, 5 * 60

    def __init__(self) -> None:
        self._times: dict[str, list[float]] = defaultdict(list)
        self._lock = threading.Lock()

    def begin(self, *keys: str) -> None:
        """Counts a try before it is checked, so that many at the same moment do not slip by."""
        now = time.monotonic()
        with self._lock:
            for key in [k for k, t in self._times.items() if t[-1] < now - self.WITHIN]:
                del self._times[key]
            recent = {k: [t for t in self._times.get(k, []) if t > now - self.WITHIN] for k in keys}
            if any(len(times) >= self.MOST for times in recent.values()):
                raise TooManyTries("Too many tries. Wait five minutes, then try again.")
            for key, times in recent.items():
                self._times[key] = [*times, now]

    def succeeded(self, *keys: str) -> None:
        with self._lock:
            for key in keys:
                self._times.pop(key, None)


@dataclass(frozen=True)
class Invitation:
    church_id: uuid.UUID
    role: Level
    name: str
    expires_at: datetime


class Invitations:
    """Codes that connect a phone. Each works once, for five minutes, and is never saved."""

    LASTS = timedelta(minutes=5)
    # Without letters and numbers that look alike.
    LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"

    def __init__(self) -> None:
        self._open: dict[str, Invitation] = {}
        self._lock = threading.Lock()

    def make(self, church_id: uuid.UUID, role: Level, name: str) -> tuple[str, Invitation]:
        code = "".join(secrets.choice(self.LETTERS) for _ in range(8))
        invitation = Invitation(church_id, role, name, utc_now() + self.LASTS)
        with self._lock:
            # A new code for the church replaces the one before.
            self._open = {k: i for k, i in self._open.items() if i.church_id != church_id}
            self._open[fingerprint(code)] = invitation
        return code, invitation

    def use(self, code: str) -> Invitation:
        typed = "".join(letter for letter in code.upper() if letter.isalnum())
        with self._lock:
            invitation = self._open.pop(fingerprint(typed), None)
        if invitation is None or invitation.expires_at <= utc_now():
            raise AccessError("This code was used already, or it is too old. Ask for a new one.")
        return invitation
