"""Cloud sync, for each church by itself."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request

from app.cloud.store import AlreadyOnline, CloudError, Offline
from app.cloud.sync import CloudSync
from app.models import Church
from app.routers.churches import CurrentChurch, DbSession
from app.schemas import (
    ChurchRead,
    CloudAnswer,
    CloudCode,
    CloudJoin,
    CloudRead,
    CloudSetUp,
    QuestionRead,
)

router = APIRouter(prefix="/api", tags=["cloud"])
CLOUD = "/churches/{church_id}/cloud"

# Every change uses PUT or DELETE. Browsers do not let another website send those here.


def get_cloud(request: Request) -> CloudSync:
    return request.app.state.cloud


Cloud = Annotated[CloudSync, Depends(get_cloud)]


@contextmanager
def explained() -> Iterator[None]:
    try:
        yield
    except AlreadyOnline as error:
        raise HTTPException(412, str(error)) from error  # the page then offers a new code
    except Offline as error:
        raise HTTPException(503, str(error)) from error
    except CloudError as error:
        raise HTTPException(409, str(error)) from error


def refuse_while_listening(request: Request) -> None:
    if request.app.state.listening_lock.locked():
        raise HTTPException(409, "Press Stop first. Comparing records would slow down listening.")


NotListening = Depends(refuse_while_listening)


def to_read(cloud: CloudSync, church_id: UUID) -> CloudRead:
    progress = cloud.progress(church_id)
    return CloudRead(
        state=cloud.state(church_id),
        running=progress.running,
        message=progress.message,
        good=progress.good,
        received=progress.received,
        last_synced_at=cloud.last_synced_at(church_id),
        questions=[QuestionRead.model_validate(one) for one in cloud.questions(church_id)],
    )


@router.get(CLOUD)
def read_cloud(church: CurrentChurch, cloud: Cloud) -> CloudRead:
    return to_read(cloud, church.id)


@router.put(f"{CLOUD}/set-up", dependencies=[NotListening])
def set_up(data: CloudSetUp, church: CurrentChurch, cloud: Cloud) -> CloudRead:
    with explained():
        cloud.set_up(church.id, data.address, data.replace)
    return to_read(cloud, church.id)


@router.put("/cloud/join", dependencies=[NotListening])
def join(data: CloudJoin, cloud: Cloud, session: DbSession) -> ChurchRead:
    with explained():
        church_id = cloud.join(data.code)
    church = session.get(Church, church_id)
    if church is None:
        raise HTTPException(409, cloud.progress(church_id).message)
    return ChurchRead.model_validate(church)


@router.put(f"{CLOUD}/code")
def show_code(church: CurrentChurch, cloud: Cloud) -> CloudCode:
    """For another computer. It is a secret, so the page asks for it only when it is needed."""
    code = cloud.codes.get(church.id)
    if not code:
        raise HTTPException(409, "This church is not connected.")
    return CloudCode(code=code)


@router.put(f"{CLOUD}/sync", dependencies=[NotListening])
def sync_now(church: CurrentChurch, cloud: Cloud) -> CloudRead:
    """Also connects again after a restore."""
    with explained():
        if cloud.state(church.id) == "paused":
            cloud.resume(church.id)
        else:
            cloud.sync(church.id)
    return to_read(cloud, church.id)


@router.put(f"{CLOUD}/questions/{{question_id}}")
def answer(question_id: UUID, data: CloudAnswer, church: CurrentChurch, cloud: Cloud) -> CloudRead:
    with explained():
        cloud.answer(church.id, question_id, data.keep)
    return to_read(cloud, church.id)


@router.delete(CLOUD)
def disconnect(church: CurrentChurch, cloud: Cloud) -> CloudRead:
    with explained():
        cloud.disconnect(church.id)
    return to_read(cloud, church.id)


@router.delete(f"{CLOUD}/online-copy")
def delete_online_copy(church: CurrentChurch, cloud: Cloud) -> CloudRead:
    with explained():
        cloud.delete_online_copy(church.id)
    return to_read(cloud, church.id)
