"""Signing in, the people of each church, connected phones, and the door for the Wi-Fi."""

import uuid
from datetime import timedelta
from typing import Annotated, Any

import segno
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.access import accounts, door
from app.access.accounts import AccessError, TooManyTries, Visitor, note
from app.access.passwords import matches, scramble
from app.access.rules import CurrentVisitor, cookie_name, is_away
from app.models import AccessEvent, LocalSetting, Membership, SignIn, User, utc_now
from app.routers.churches import CurrentChurch, DbSession
from app.schemas import (
    AccessEventRead,
    NetworkChange,
    NetworkRead,
    OwnerCreate,
    PasswordChange,
    PersonChange,
    PersonCreate,
    PersonRead,
    PhoneCode,
    PhoneInvite,
    PhoneLink,
    PhoneRead,
    PhoneUse,
    SessionRead,
    SignInRequest,
)

router = APIRouter(prefix="/api", tags=["access"])
PEOPLE = "/churches/{church_id}/people"
PHONES = "/churches/{church_id}/phones"
DOOR_OPEN = "door_open"

# Every change uses PUT, PATCH or DELETE. Browsers do not let another website send those here.


def describe(visitor: Visitor) -> SessionRead:
    return SessionRead(
        sign_in_on=visitor.sign_in_on,
        away=visitor.away,
        signed_in=visitor.known,
        name=visitor.name,
        username=visitor.username,
        owner=visitor.owner,
        churches=visitor.churches,
    )


@router.get("/session")
def read_session(visitor: CurrentVisitor) -> SessionRead:
    return describe(visitor)


def welcome(
    session: Session, request: Request, response: Response, stays: timedelta, **who: Any
) -> SessionRead:
    away = is_away(request)
    # Whoever used this browser before is signed out.
    if old := request.cookies.get(cookie_name(away)):
        session.execute(delete(SignIn).where(SignIn.token_hash == accounts.fingerprint(old)))
    token = accounts.start(session, stays, **who)
    session.commit()
    response.set_cookie(
        cookie_name(away),
        token,
        max_age=int(timedelta(days=400).total_seconds()),  # the data file decides when it ends
        path="/",
        httponly=True,
        samesite="strict",
        secure=away,
    )
    return describe(accounts.find_visitor(session, token, away))


def try_keys(request: Request, username: str = "") -> list[str]:
    where = f"away {request.client.host if request.client else ''}" if is_away(request) else "here"
    side = where.split()[0]
    return [where, f"{side} name {username.strip().lower()}"] if username else [where]


def begin_try(request: Request, keys: list[str]) -> None:
    try:
        request.app.state.tries.begin(*keys)
    except TooManyTries as error:
        raise HTTPException(429, str(error)) from error


@router.put("/session/owner", status_code=201)
def make_owner(
    data: OwnerCreate, request: Request, response: Response, session: DbSession
) -> SessionRead:
    """The first account. From then on, everybody signs in."""
    check_new_password(data.password, data.username)
    if accounts.sign_in_on(session):
        raise HTTPException(409, "Sign-in is already turned on.")
    user = User(
        username=data.username, name=data.name, password=scramble(data.password), owner=True
    )
    session.add(user)
    session.flush()
    note(session, data.name, "Turned sign-in on, and became the owner")
    return welcome(
        session, request, response, accounts.STAYS_HERE, user_id=user.id, name="Password"
    )


@router.put("/session")
def sign_in(
    data: SignInRequest, request: Request, response: Response, session: DbSession
) -> SessionRead:
    keys = try_keys(request, data.username)
    begin_try(request, keys)
    user = accounts.check_password(session, data.username, data.password)
    where = "over the Wi-Fi" if is_away(request) else "at this computer"
    if user is None:
        note(session, data.username, f"Could not sign in {where}: wrong user name or password")
        session.commit()
        raise HTTPException(401, "The user name or the password is not right.")
    request.app.state.tries.succeeded(*keys)
    note(session, user.name, f"Signed in {where}")
    stays = accounts.STAYS_AWAY if is_away(request) else accounts.STAYS_HERE
    return welcome(session, request, response, stays, user_id=user.id, name="Password")


@router.delete("/session")
def sign_out(
    visitor: CurrentVisitor, request: Request, response: Response, session: DbSession
) -> SessionRead:
    if visitor.sign_in_id:
        session.execute(delete(SignIn).where(SignIn.id == visitor.sign_in_id))
        session.commit()
    away = is_away(request)
    response.delete_cookie(
        cookie_name(away), path="/", httponly=True, samesite="strict", secure=away
    )
    return describe(accounts.find_visitor(session, None, away))


@router.put("/session/password", status_code=204)
def change_password(
    data: PasswordChange, visitor: CurrentVisitor, request: Request, session: DbSession
) -> None:
    user = session.get(User, visitor.user_id) if visitor.user_id else None
    if user is None:
        raise HTTPException(409, "There is no password to change here.")
    keys = try_keys(request, user.username)
    begin_try(request, keys)
    if not matches(data.current, user.password):
        raise HTTPException(409, "The present password is not right.")
    request.app.state.tries.succeeded(*keys)
    check_new_password(data.new, user.username)
    user.password = scramble(data.new)
    accounts.end_sign_ins(session, user.id, keep=visitor.sign_in_id)
    note(session, user.name, "Changed their password")
    session.commit()


def check_new_password(password: str, username: str) -> None:
    if username in password.lower():
        raise HTTPException(422, "Choose a password that does not contain the user name.")
    if len(set(password)) < 5:
        raise HTTPException(422, "Choose a password with more different letters or numbers.")


# People


def to_person(user: User, role: str, visitor: Visitor, elsewhere: bool) -> PersonRead:
    return PersonRead(
        id=user.id,
        name=user.name,
        username=user.username,
        role="owner" if user.owner else role,
        you=user.id == visitor.user_id,
        # Otherwise the administrator of one church could enter another church as this person.
        can_set_password=not user.owner and (visitor.owner or not elsewhere),
    )


def is_elsewhere(session: Session, user_id: uuid.UUID, church_id: uuid.UUID) -> bool:
    query = select(func.count()).select_from(Membership)
    query = query.where(Membership.user_id == user_id, Membership.church_id != church_id)
    return session.scalar(query) > 0


@router.get(PEOPLE)
def list_people(
    church: CurrentChurch, visitor: CurrentVisitor, session: DbSession
) -> list[PersonRead]:
    query = (
        select(User, Membership.role)
        .outerjoin(
            Membership, (Membership.user_id == User.id) & (Membership.church_id == church.id)
        )
        .where(User.owner | Membership.role.is_not(None))
        .order_by(User.owner.desc(), User.name)
    )
    return [
        to_person(user, role, visitor, is_elsewhere(session, user.id, church.id))
        for user, role in session.execute(query)
    ]


@router.put(PEOPLE, status_code=201)
def add_person(
    data: PersonCreate, church: CurrentChurch, visitor: CurrentVisitor, session: DbSession
) -> PersonRead:
    if not visitor.sign_in_on:
        raise HTTPException(409, "Turn sign-in on first, by making the owner's account.")
    user = session.scalar(select(User).where(User.username == data.username))
    if user and visitor.owner and not user.owner and not data.password:
        # The owner lets a person into one more church.
        if session.get(Membership, (user.id, church.id)):
            raise HTTPException(409, f"{user.name} is already in this church.")
    elif user:
        more = " To add that person here too, leave the password empty." if visitor.owner else ""
        raise HTTPException(409, f"This user name is taken.{more}")
    elif not data.password:
        raise HTTPException(422, "Type a password for the new person.")
    else:
        check_new_password(data.password, data.username)
        user = User(username=data.username, name=data.name, password=scramble(data.password))
        session.add(user)
    try:
        session.flush()
        session.add(Membership(user_id=user.id, church_id=church.id, role=data.role))
        note(session, visitor.name, f"Added {user.name} to {church.name} as {data.role}")
        session.commit()
    except IntegrityError as error:
        raise HTTPException(409, "This user name is taken.") from error
    return to_person(user, data.role, visitor, is_elsewhere(session, user.id, church.id))


def get_member(
    user_id: uuid.UUID, church: CurrentChurch, session: DbSession
) -> tuple[User, Membership]:
    member = session.get(Membership, (user_id, church.id))
    if member is None:
        raise HTTPException(404, "This person is no longer in the list")
    return session.get_one(User, user_id), member


Member = Annotated[tuple[User, Membership], Depends(get_member)]


@router.patch(f"{PEOPLE}/{{user_id}}")
def change_person(
    data: PersonChange,
    person: Member,
    church: CurrentChurch,
    visitor: CurrentVisitor,
    session: DbSession,
) -> PersonRead:
    user, member = person
    elsewhere = is_elsewhere(session, user.id, church.id)
    if data.role:
        member.role = data.role
        note(session, visitor.name, f"Made {user.name} {data.role} in {church.name}")
    if data.password:
        if not to_person(user, member.role, visitor, elsewhere).can_set_password:
            raise HTTPException(
                403, "This person also belongs to another church, so only the owner may do this."
            )
        check_new_password(data.password, user.username)
        user.password = scramble(data.password)
        accounts.end_sign_ins(session, user.id)
        note(session, visitor.name, f"Set a new password for {user.name}")
    session.commit()
    return to_person(user, member.role, visitor, elsewhere)


@router.delete(f"{PEOPLE}/{{user_id}}", status_code=204)
def remove_person(
    person: Member, church: CurrentChurch, visitor: CurrentVisitor, session: DbSession
) -> None:
    user, member = person
    note(session, visitor.name, f"Removed {user.name} from {church.name}")
    if is_elsewhere(session, user.id, church.id) or user.owner:
        session.delete(member)
    else:
        session.delete(user)  # their sign-ins and memberships go with them
    session.commit()


# Phones


@router.get(PHONES)
def list_phones(church: CurrentChurch, session: DbSession) -> list[PhoneRead]:
    query = select(SignIn).where(SignIn.church_id == church.id, SignIn.expires_at > utc_now())
    phones = session.scalars(query.order_by(SignIn.created_at.desc()))
    return [PhoneRead.model_validate(phone) for phone in phones]


@router.put(PHONES)
def invite_phone(data: PhoneInvite, church: CurrentChurch, request: Request) -> PhoneCode:
    """A code to scan. It works once, for five minutes."""
    state = request.app.state
    if not state.door.is_open:
        raise HTTPException(409, "Phones are not allowed yet. The owner can turn this on.")
    found = door.addresses()
    if not found:
        raise HTTPException(409, "This computer is not connected to a Wi-Fi or network now.")
    code, invitation = state.invitations.make(church.id, data.role, data.name)
    links = []
    for address in found:
        page = f"https://{address}:{state.door.port}/remote"
        # What follows "#" stays in the phone's browser until the page sends it, encrypted.
        square = segno.make(f"{page}#{code}", error="m")
        links.append(
            PhoneLink(address=page, square=square.svg_data_uri(scale=6, border=3, light="#fff"))
        )
    return PhoneCode(code=f"{code[:4]}-{code[4:]}", expires_at=invitation.expires_at, links=links)


@router.put("/session/phone")
def connect_phone(
    data: PhoneUse, request: Request, response: Response, session: DbSession
) -> SessionRead:
    keys = try_keys(request)
    begin_try(request, keys)
    try:
        invitation = request.app.state.invitations.use(data.code)
    except AccessError as error:
        raise HTTPException(409, str(error)) from error
    request.app.state.tries.succeeded(*keys)
    note(session, invitation.name, "Connected a phone")
    return welcome(
        session,
        request,
        response,
        accounts.STAYS_PHONE,
        church_id=invitation.church_id,
        role=invitation.role,
        name=invitation.name,
    )


@router.delete(f"{PHONES}/{{phone_id}}", status_code=204)
def disconnect_phone(
    phone_id: uuid.UUID, church: CurrentChurch, visitor: CurrentVisitor, session: DbSession
) -> None:
    phone = session.get(SignIn, phone_id)
    if phone is None or phone.church_id != church.id:
        raise HTTPException(404, "This phone is no longer connected")
    note(session, visitor.name, f"Disconnected the phone of {phone.name}")
    session.delete(phone)
    session.commit()


# The door


def to_network(request: Request) -> NetworkRead:
    opened = request.app.state.door
    return NetworkRead(
        on=opened.is_open,
        problem=opened.problem,
        addresses=[f"https://{address}:{opened.port}" for address in door.addresses()],
    )


@router.get("/network")
def read_network(request: Request) -> NetworkRead:
    return to_network(request)


@router.put("/network")
def change_network(
    data: NetworkChange, request: Request, visitor: CurrentVisitor, session: DbSession
) -> NetworkRead:
    if data.on and not visitor.sign_in_on:
        raise HTTPException(409, "Turn sign-in on first, by making the owner's account.")
    session.merge(LocalSetting(key=DOOR_OPEN, value="yes" if data.on else "no"))
    note(session, visitor.name, f"Turned the Wi-Fi connection {'on' if data.on else 'off'}")
    session.commit()
    opened = request.app.state.door
    if data.on:
        opened.open()
    else:
        opened.close()
    return to_network(request)


def should_be_open(session: Session) -> bool:
    """When SautiNexa starts. Never without accounts, because then nobody has to sign in."""
    setting = session.get(LocalSetting, DOOR_OPEN)
    return setting is not None and setting.value == "yes" and accounts.sign_in_on(session)


@router.get("/access-events")
def list_events(session: DbSession) -> list[AccessEventRead]:
    query = select(AccessEvent).order_by(AccessEvent.id.desc()).limit(50)
    return [AccessEventRead.model_validate(one) for one in session.scalars(query)]
