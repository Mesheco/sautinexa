"""Churches, and the services that belong to each church."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.access.rules import CurrentVisitor
from app.database import get_session
from app.models import Campus, Church, Service
from app.schemas import (
    CampusRead,
    CampusWrite,
    ChurchChange,
    ChurchCreate,
    ChurchRead,
    ServiceCreate,
    ServiceRead,
)

router = APIRouter(prefix="/api/churches", tags=["churches"])
DbSession = Annotated[Session, Depends(get_session)]


def get_church(church_id: uuid.UUID, session: DbSession) -> Church:
    church = session.get(Church, church_id)
    if church is None:
        raise HTTPException(404, "Church not found")
    return church


CurrentChurch = Annotated[Church, Depends(get_church)]


def get_service(service_id: uuid.UUID, church: CurrentChurch, session: DbSession) -> Service:
    """Finds a service only through its own church."""
    service = session.get(Service, service_id)
    if service is None or service.church_id != church.id:
        raise HTTPException(404, "Service not found")
    return service


CurrentService = Annotated[Service, Depends(get_service)]


def save(session: Session, record: Church | Campus | Service, duplicate_message: str) -> None:
    session.add(record)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(409, duplicate_message) from error


@router.get("", response_model=list[ChurchRead])
def list_churches(session: DbSession, visitor: CurrentVisitor):
    """Only the churches in which this person has something to do."""
    churches = session.scalars(select(Church).order_by(Church.name))
    return [church for church in churches if visitor.may("remote", church.id)]


@router.post("", response_model=ChurchRead, status_code=201)
def create_church(data: ChurchCreate, session: DbSession):
    church = Church(**data.model_dump())
    save(session, church, "A church with this name already exists")
    return church


@router.patch("/{church_id}", response_model=ChurchRead)
def change_church(data: ChurchChange, church: CurrentChurch, session: DbSession):
    church.name, church.location = data.name, data.location
    save(session, church, "A church with this name already exists")
    return church


@router.get("/{church_id}/campuses", response_model=list[CampusRead])
def list_campuses(church: CurrentChurch, session: DbSession):
    query = select(Campus).where(Campus.church_id == church.id).order_by(Campus.name)
    return session.scalars(query).all()


def check_campus_name(session: Session, church: Church, name: str, but: Campus | None = None):
    same = select(Campus.id).where(
        Campus.church_id == church.id, func.lower(Campus.name) == name.lower()
    )
    if session.scalar(same.where(Campus.id != but.id) if but else same):
        raise HTTPException(409, "This church already has a campus with this name")


@router.post("/{church_id}/campuses", response_model=CampusRead, status_code=201)
def create_campus(data: CampusWrite, church: CurrentChurch, session: DbSession):
    check_campus_name(session, church, data.name)
    campus = Campus(church_id=church.id, **data.model_dump())
    session.add(campus)
    session.commit()
    return campus


def get_campus(campus_id: uuid.UUID, church: CurrentChurch, session: DbSession) -> Campus:
    campus = session.get(Campus, campus_id)
    if campus is None or campus.church_id != church.id:
        raise HTTPException(404, "Campus not found")
    return campus


CurrentCampus = Annotated[Campus, Depends(get_campus)]


@router.patch("/{church_id}/campuses/{campus_id}", response_model=CampusRead)
def change_campus(
    data: CampusWrite, church: CurrentChurch, campus: CurrentCampus, session: DbSession
):
    check_campus_name(session, church, data.name, campus)
    campus.name, campus.location = data.name, data.location
    session.commit()
    return campus


@router.delete("/{church_id}/campuses/{campus_id}", status_code=204)
def delete_campus(campus: CurrentCampus, session: DbSession) -> None:
    """Its services stay, without a campus."""
    session.delete(campus)
    session.commit()


@router.get("/{church_id}/services", response_model=list[ServiceRead])
def list_services(church: CurrentChurch, session: DbSession):
    query = select(Service).where(Service.church_id == church.id).order_by(Service.starts_at.desc())
    return session.scalars(query).all()


@router.post("/{church_id}/services", response_model=ServiceRead, status_code=201)
def create_service(data: ServiceCreate, church: CurrentChurch, session: DbSession):
    if data.campus_id:
        get_campus(data.campus_id, church, session)
    service = Service(church_id=church.id, **data.model_dump())
    save(session, service, "This church already has a service with this name and time")
    return service


@router.patch("/{church_id}/services/{service_id}", response_model=ServiceRead)
def change_service(
    data: ServiceCreate, church: CurrentChurch, service: CurrentService, session: DbSession
):
    if data.campus_id:
        get_campus(data.campus_id, church, session)
    for key, value in data.model_dump().items():
        setattr(service, key, value)
    save(session, service, "This church already has a service with this name and time")
    return service
