"""Churches, and the services that belong to each church."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_session
from app.models import Church, Service
from app.schemas import ChurchCreate, ChurchRead, ServiceCreate, ServiceRead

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


def save(session: Session, record: Church | Service, duplicate_message: str) -> None:
    session.add(record)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(409, duplicate_message) from error


@router.get("", response_model=list[ChurchRead])
def list_churches(session: DbSession):
    return session.scalars(select(Church).order_by(Church.name)).all()


@router.post("", response_model=ChurchRead, status_code=201)
def create_church(data: ChurchCreate, session: DbSession):
    church = Church(**data.model_dump())
    save(session, church, "A church with this name already exists")
    return church


@router.get("/{church_id}/services", response_model=list[ServiceRead])
def list_services(church: CurrentChurch, session: DbSession):
    query = select(Service).where(Service.church_id == church.id).order_by(Service.starts_at.desc())
    return session.scalars(query).all()


@router.post("/{church_id}/services", response_model=ServiceRead, status_code=201)
def create_service(data: ServiceCreate, church: CurrentChurch, session: DbSession):
    service = Service(church_id=church.id, **data.model_dump())
    save(session, service, "This church already has a service with this name and time")
    return service
