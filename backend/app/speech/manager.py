"""Downloads, checks and removes speech models while SautiNexa is running."""

import logging
import shutil
import threading
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from app.speech.models import (
    ENGLISH_MODEL,
    NEEDED,
    OLD_FOLDERS,
    DownloadError,
    SpeechModel,
    free_space,
    install,
)

logger = logging.getLogger(__name__)
Task = Literal["waiting", "downloading", "checking"]


class ModelError(Exception):
    """Something that cannot be done now. The message says why."""


@dataclass
class Progress:
    task: Task | None = None
    percent: int | None = None
    message: str = ""
    good: bool | None = None


class ModelManager:
    """Does one task at a time, so that two downloads do not share a slow connection."""

    def __init__(
        self,
        models_dir: Path,
        unload: Callable[[], None],
        listening_lock: threading.Lock,
        models: Sequence[SpeechModel] = NEEDED,
    ) -> None:
        self.folder = models_dir
        self.models = {model.name: model for model in models}
        self.progress = {name: Progress() for name in self.models}
        self._unload = unload
        self._listening_lock = listening_lock
        self._one_at_a_time = threading.Lock()
        self._starting = threading.Lock()

    @staticmethod
    def removable(model: SpeechModel) -> bool:
        """Everything else is needed for Kiswahili, and English needs that model too."""
        return model.name == ENGLISH_MODEL.name

    def free_space(self) -> int:
        return free_space(self.folder)

    def old_files(self) -> int:
        return sum(
            file.stat().st_size
            for name in OLD_FOLDERS
            for file in (self.folder / name).rglob("*")
            if file.is_file()
        )

    def download(self, name: str) -> None:
        self._start(name, self._download)

    def check(self, name: str) -> None:
        self._start(name, self._check)

    def remove(self, name: str) -> None:
        model = self._find(name)
        if not self.removable(model):
            raise ModelError("SautiNexa cannot listen without this model.")
        with self._starting:
            if self.progress[name].task:
                raise ModelError("Wait until the work on this model has ended.")
            self._delete(model.name)
            self.progress[name] = Progress()

    def remove_old_files(self) -> None:
        for name in OLD_FOLDERS:
            self._delete(name)

    def _delete(self, name: str) -> None:
        if not self._listening_lock.acquire(blocking=False):
            raise ModelError("Press Stop before you remove a speech model.")
        try:
            self._unload()
            if (self.folder / name).exists():
                shutil.rmtree(self.folder / name)
        except OSError as error:
            raise ModelError(f"Some files could not be removed: {error}") from error
        finally:
            self._listening_lock.release()

    def _find(self, name: str) -> SpeechModel:
        if name not in self.models:
            raise ModelError("There is no such speech model.")
        return self.models[name]

    def _start(self, name: str, work: Callable[[SpeechModel, Progress], None]) -> None:
        model = self._find(name)
        with self._starting:
            if self.progress[name].task:
                return  # it was pressed twice
            progress = self.progress[name] = Progress(task="waiting")

        def run() -> None:
            with self._one_at_a_time:
                try:
                    work(model, progress)
                except DownloadError as error:
                    progress.message, progress.good = str(error), False
                except Exception as error:
                    logger.exception("Work on the model %s failed", name)
                    progress.message, progress.good = f"This did not work: {error}", False
                progress.task = None

        # If SautiNexa is closed meanwhile, the next download continues where this one stopped.
        threading.Thread(target=run, name=f"model-{name}", daemon=True).start()

    def _download(self, model: SpeechModel, progress: Progress) -> None:
        def report(percent: int) -> None:
            progress.percent = percent

        progress.task, progress.percent = "downloading", 0
        try:
            install(model, self.folder, report, self._while_not_listening())
        finally:
            progress.percent = None
        progress.message, progress.good = "Installed and ready.", True

    def _check(self, model: SpeechModel, progress: Progress) -> None:
        progress.task = "checking"
        progress.good = model.undamaged(self.folder)
        progress.message = (
            "Every file is complete."
            if progress.good
            else "Some files are missing or damaged. Press Download again."
        )

    @contextmanager
    def _while_not_listening(self) -> Iterator[None]:
        with self._listening_lock:  # waits until the operator presses Stop
            self._unload()
            yield
