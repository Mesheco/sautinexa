"""Backup copies: making them, saving them elsewhere, and putting one back."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from app import backup
from app.access.accounts import note
from app.access.rules import CurrentVisitor
from app.backup import BackupError
from app.routers.churches import DbSession
from app.schemas import BackupList, BackupRead

router = APIRouter(prefix="/api/backups", tags=["backups"])
MAX_UPLOAD_BYTES = 1_000_000_000

# Every change uses PUT. Browsers do not let another website send that here.


@contextmanager
def explained() -> Iterator[None]:
    try:
        yield
    except BackupError as error:
        raise HTTPException(409, str(error)) from error


@router.get("")
def list_backups(request: Request) -> BackupList:
    settings = request.app.state.settings
    return BackupList(
        folder=str(settings.backups_dir),
        backups=[BackupRead.model_validate(one) for one in backup.list_backups(settings)],
    )


@router.put("", status_code=201)
def make_backup(request: Request) -> BackupRead:
    with explained():
        return BackupRead.model_validate(backup.make_backup(request.app.state.settings, "manual"))


@router.put("/file", status_code=201)
async def add_backup(request: Request) -> BackupRead:
    """Takes in a backup file. It changes no records until somebody restores it."""
    settings = request.app.state.settings
    with explained(), backup.working_folder(settings) as folder:
        file = folder / "added.zip"
        size = 0
        with file.open("wb") as copy:
            async for chunk in request.stream():
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "This file is too large to be a SautiNexa backup.")
                copy.write(chunk)
        added = await run_in_threadpool(backup.add_backup, settings, Path(file))
        return BackupRead.model_validate(added)


@router.get("/{name}/file")
def save_elsewhere(name: str, request: Request) -> FileResponse:
    with explained():
        path = backup.find_backup(request.app.state.settings, name)
    return FileResponse(path, media_type="application/zip", filename=name)


@router.put("/{name}/restore")
def restore(
    name: str, request: Request, visitor: CurrentVisitor, session: DbSession
) -> BackupRead | None:
    """Replaces all records. Returns the backup of what was there before."""
    state = request.app.state
    if not state.listening_lock.acquire(blocking=False):
        raise HTTPException(409, "Press Stop before you restore a backup.")
    try:
        if state.stages.showing():
            raise HTTPException(409, "Clear the projector before you restore a backup.")
        with explained(), state.cloud.held():
            before = backup.restore(state.settings, name)
        note(session, visitor.name, f"Restored the backup {name}")
        session.commit()
        state.stages.restyle()
    finally:
        state.listening_lock.release()
    return before and BackupRead.model_validate(before)
