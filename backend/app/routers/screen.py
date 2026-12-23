"""The projector: what is on it, how it looks, and the live connection of its pages."""

import asyncio
import hashlib
import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, WebSocket
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.access.rules import allowed, from_our_page, look_up
from app.models import Church, ChurchImage, ChurchStyle, ScriptureDetection
from app.presentation.stage import DEFAULT_STYLE, Stage, StageError, View, Watcher
from app.routers.churches import CurrentChurch, DbSession
from app.routers.scripture import SERVICE, get_detection
from app.schemas import ScreenChange, StyleChange

router = APIRouter(prefix="/api", tags=["screen"])
SCREEN = "/churches/{church_id}/screen"
CHECK_AGAIN_SECONDS = 5
MAX_IMAGE_BYTES = 10_000_000
ImageKind = Literal["logo", "background"]


def get_stage(church: CurrentChurch, request: Request) -> Stage:
    return request.app.state.stages.of(church.id)


CurrentStage = Annotated[Stage, Depends(get_stage)]


# Every change uses PUT, PATCH or DELETE. Browsers do not let another website send those here.


@router.put(f"{SERVICE}/scripture/{{detection_id}}/projection", status_code=204)
def project(
    detection: Annotated[ScriptureDetection, Depends(get_detection)], stage: CurrentStage
) -> None:
    """Puts an approved passage on the screen."""
    try:
        stage.show(detection)
    except StageError as error:
        raise HTTPException(409, str(error)) from error


@router.get(SCREEN)
def read_screen(stage: CurrentStage) -> dict[str, Any]:
    """For a phone whose browser refuses the live connection."""
    return stage.state()


@router.patch(SCREEN, status_code=204)
def change_screen(data: ScreenChange, stage: CurrentStage) -> None:
    try:
        if data.action in ("next", "previous"):
            stage.turn(data.action, data.version)
        elif data.action == "clear":
            stage.clear()
        else:
            stage.hide(data.action == "hide")
    except StageError as error:
        raise HTTPException(409, str(error)) from error


@router.patch(f"{SCREEN}/style", status_code=204)
def change_style(
    data: StyleChange, church: CurrentChurch, stage: CurrentStage, session: DbSession
) -> None:
    if data.theme == "picture" and session.get(ChurchImage, (church.id, "background")) is None:
        raise HTTPException(409, "Choose a background picture first.")
    style = session.get(ChurchStyle, church.id)
    if style is None:
        style = ChurchStyle(church_id=church.id, **DEFAULT_STYLE)
        session.add(style)
    for key, value in data.model_dump(exclude_none=True).items():
        setattr(style, key, value)
    session.commit()
    stage.restyle()


def image_type(data: bytes) -> str | None:
    """Looks at the file itself, because its name can be wrong. SVG is refused: it can hold code."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


async def read_image(request: Request) -> bytes:
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_IMAGE_BYTES:
            raise HTTPException(413, "This picture is larger than 10 MB. Choose a smaller one.")
    return bytes(data)


@router.put(f"{SCREEN}/images/{{kind}}", status_code=204)
def save_image(
    kind: ImageKind,
    data: Annotated[bytes, Depends(read_image)],
    church: CurrentChurch,
    stage: CurrentStage,
    session: DbSession,
) -> None:
    media_type = image_type(data)
    if media_type is None:
        raise HTTPException(422, "Choose a PNG, JPEG or WebP picture.")
    image = session.get(ChurchImage, (church.id, kind))
    if image is None:
        image = ChurchImage(church_id=church.id, kind=kind)
        session.add(image)
    image.media_type, image.data = media_type, data
    image.version = hashlib.sha256(data).hexdigest()[:16]
    session.commit()
    stage.restyle()


@router.delete(f"{SCREEN}/images/{{kind}}", status_code=204)
def delete_image(
    kind: ImageKind, church: CurrentChurch, stage: CurrentStage, session: DbSession
) -> None:
    if image := session.get(ChurchImage, (church.id, kind)):
        session.delete(image)
    style = session.get(ChurchStyle, church.id)
    if kind == "background" and style and style.theme == "picture":
        style.theme = DEFAULT_STYLE["theme"]
    session.commit()
    stage.restyle()


@router.get(f"{SCREEN}/images/{{kind}}")
def read_image_file(kind: ImageKind, church: CurrentChurch, session: DbSession) -> Response:
    image = session.get(ChurchImage, (church.id, kind))
    if image is None:
        raise HTTPException(404, "There is no picture")
    # The address changes with the picture, so a page can keep its copy.
    headers = {"Cache-Control": "private, max-age=31536000", "X-Content-Type-Options": "nosniff"}
    return Response(image.data, media_type=image.media_type, headers=headers)


@router.websocket(f"{SCREEN}/live")
async def watch_screen(websocket: WebSocket, church_id: uuid.UUID, view: View) -> None:
    """Sends the screen when a page opens, and again after every change. It accepts no commands."""
    if not from_our_page(websocket):
        await websocket.close(1008)
        return
    stage = await run_in_threadpool(find_stage, websocket, church_id)
    if stage is None:
        await websocket.close(1008)
        return
    await websocket.accept()
    watcher = stage.watch(view)
    sender = asyncio.create_task(send_states(websocket, watcher))
    receiving = asyncio.create_task(until_closed(websocket))
    try:
        while not (await asyncio.wait({receiving}, timeout=CHECK_AGAIN_SECONDS))[0]:
            # A phone may have been disconnected, or a person removed, in the meantime.
            if await run_in_threadpool(lambda: allowed(websocket, look_up(websocket))):
                await websocket.close(1008)
                break
    finally:
        receiving.cancel()
        sender.cancel()
        stage.leave(watcher)


async def until_closed(websocket: WebSocket) -> None:
    while (await websocket.receive())["type"] != "websocket.disconnect":
        pass


def find_stage(websocket: WebSocket, church_id: uuid.UUID) -> Stage | None:
    with Session(websocket.app.state.engine) as session:
        if session.get(Church, church_id) is None:
            return None
    return websocket.app.state.stages.of(church_id)


async def send_states(websocket: WebSocket, watcher: Watcher) -> None:
    while True:
        await websocket.send_json(await watcher.messages.get())
