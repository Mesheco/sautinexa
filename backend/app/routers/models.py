"""The speech models on this computer."""

from fastapi import APIRouter, HTTPException, Request

from app.schemas import ModelList, ModelRead
from app.speech.manager import ModelError, ModelManager

router = APIRouter(prefix="/api/models", tags=["models"])

# Every change uses PUT or DELETE. Browsers do not let another website send those here.


def to_list(manager: ModelManager) -> ModelList:
    return ModelList(
        models=[
            ModelRead(
                name=model.name,
                description=model.description,
                licence=model.licence,
                download_size=model.size,
                installed=model.installed(manager.folder),
                removable=manager.removable(model),
                **vars(manager.progress[model.name]),
            )
            for model in manager.models.values()
        ],
        free_space=manager.free_space(),
        old_files=manager.old_files(),
    )


@router.get("")
def list_models(request: Request) -> ModelList:
    return to_list(request.app.state.models)


@router.delete("/old-files")
def remove_old_files(request: Request) -> ModelList:
    return change(request, lambda manager: manager.remove_old_files())


@router.put("/{name}/download")
def download(name: str, request: Request) -> ModelList:
    return change(request, lambda manager: manager.download(name))


@router.put("/{name}/check")
def check(name: str, request: Request) -> ModelList:
    return change(request, lambda manager: manager.check(name))


@router.delete("/{name}")
def remove(name: str, request: Request) -> ModelList:
    return change(request, lambda manager: manager.remove(name))


def change(request: Request, action) -> ModelList:
    manager = request.app.state.models
    try:
        action(manager)
    except ModelError as error:
        raise HTTPException(409, str(error)) from error
    return to_list(manager)
