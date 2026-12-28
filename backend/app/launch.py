"""Starts an installed SautiNexa: gets everything ready, then opens the dashboard.

The Windows installer makes a shortcut to: python -m app.launch
From the source folder, scripts/start.ps1 does the same with a separate server for the dashboard.
"""

import ctypes
import json
import os
import shutil
import socket
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from contextlib import closing
from pathlib import Path

import uvicorn
from alembic import command
from starlette.exceptions import HTTPException
from starlette.responses import PlainTextResponse, Response
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Receive, Scope, Send

from app.backup import BackupError, DamagedDatabase, backup_today, database_file
from app.config import APP_VERSION, HOW_TO_RESTORE, Settings
from app.database import alembic_config

# The same address as before the installer, so the browser keeps its permission for the microphone,
# and OBS keeps working.
PORT = 5173
ADDRESS = f"http://127.0.0.1:{PORT}"
PAGES = ("/", "/projector", "/remote", "/pastor")
# Where SautiNexa was before it had an installer.
EARLIER = Path("C:/Projects/sautinexa/backend")
KEEP_AWAKE = 0x80000000 | 0x00000001 | 0x00000002  # until it ends, the computer and the screens


class Problem(Exception):
    """A reason not to start, explained for the operator."""


class Front:
    """Gives the browser the finished dashboard, and passes everything else to the backend."""

    def __init__(self, app: ASGIApp, dashboard: Path) -> None:
        self._app = app
        self._files = StaticFiles(directory=dashboard)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # The API itself also answers "lifespan", which starts and stops the backend.
        if scope["type"] != "http" or scope["path"].startswith("/api/"):
            await self._app(scope, receive, send)
            return
        page = scope["path"] in PAGES
        response: Response
        try:
            response = await self._files.get_response(
                "index.html" if page else scope["path"].lstrip("/"), scope
            )
        except HTTPException as error:
            response = PlainTextResponse("This page does not exist.", error.status_code)
        if page:
            response.headers["Cache-Control"] = "no-cache"  # an update must show at once
        await response(scope, receive, send)


def running_version(address: str = ADDRESS) -> str | None:
    """The version of the SautiNexa that already answers, or None when nothing does."""
    try:
        with urllib.request.urlopen(f"{address}/api/health", timeout=5) as answer:
            return str(json.load(answer)["version"])
    except urllib.error.HTTPError as error:
        try:
            return str(json.load(error)["version"])  # it runs, but its database has a problem
        except (ValueError, KeyError, TypeError):
            return None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def in_use(port: int) -> bool:
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def bring_earlier_data(settings: Settings, earlier: Path = EARLIER) -> bool:
    """Copies the records from the folder that SautiNexa used before. That folder stays as it is."""
    target = database_file(settings)
    source = earlier / "data" / target.name
    if target.exists() or not source.is_file():
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    for name in ("wifi-certificate.pem", "cloud-connections.json"):
        if (source.parent / name).is_file():
            shutil.copy2(source.parent / name, target.parent / name)
    bring_models(earlier / "models", settings.models_dir)
    # The records come last and in one step. If this is interrupted, it starts again next time.
    part = target.with_suffix(".part")
    part.unlink(missing_ok=True)
    try:
        with closing(sqlite3.connect(source)) as old, closing(sqlite3.connect(part)) as new:
            old.backup(new)
            if new.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise sqlite3.DatabaseError("the check failed")
    except sqlite3.Error as error:
        part.unlink(missing_ok=True)
        raise Problem(f"The records in {source} could not be copied: {error}.") from error
    os.replace(part, target)
    return True


def bring_models(source: Path, target: Path) -> None:
    """The speech models are large, so both folders share the same files where Windows allows it."""
    for file in source.rglob("*"):
        copy = target / file.relative_to(source)
        if not file.is_file() or copy.exists():
            continue
        copy.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(file, copy)
        except OSError:
            part = copy.with_name(copy.name + ".part")
            shutil.copyfile(file, part)
            os.replace(part, copy)


def prepare(settings: Settings) -> None:
    if bring_earlier_data(settings):
        print("Your records from C:\\Projects\\sautinexa were copied. Use only this SautiNexa now.")
    try:
        if made := backup_today(settings):
            print(f"Backup saved: {settings.backups_dir / made.name}")
    except DamagedDatabase as error:
        raise Problem(f"The data file is damaged. Please {HOW_TO_RESTORE}.") from error
    except BackupError as error:
        print(f"SautiNexa starts without a new backup. {error}")
    migrations = alembic_config(settings.database_url)
    migrations.attributes["quiet"] = True  # its messages would only worry people here
    command.upgrade(migrations, "head")


def first_page() -> str:
    """The second shortcut opens the Pastor's Desk, with its own sign-in."""
    return f"{ADDRESS}/pastor" if "--pastor" in sys.argv else ADDRESS


def open_when_ready(server: uvicorn.Server) -> None:
    while not server.started:
        if server.should_exit:
            return
        time.sleep(0.2)
    print(
        f"\nSautiNexa {APP_VERSION} is running at {ADDRESS}\n\n"
        "Keep this window open while you use SautiNexa. You can make it small.\n"
        "To stop SautiNexa, close this window.\n",
        flush=True,
    )
    if "--no-browser" not in sys.argv:
        webbrowser.open(first_page())


def start() -> None:
    settings = Settings()
    if version := running_version():
        if version == APP_VERSION and not in_use(8000):
            webbrowser.open(first_page())  # the shortcut was pressed twice
            return
        raise Problem(
            "Another SautiNexa is running. Close its black window, then start this one. "
            "If you cannot find that window, restart the computer."
        )
    if in_use(PORT):
        raise Problem(f"Another program uses port {PORT}. Restart the computer and try again.")
    print("Starting SautiNexa. The first time can take a minute...", flush=True)
    prepare(settings)

    from app.main import app  # opens the database, so it must come after prepare()

    missing = [m for m in app.state.models.models.values() if not m.installed(settings.models_dir)]
    for model in missing:
        app.state.models.download(model.name)
    if missing:
        size = sum(model.size for model in missing) // 1_000_000
        print(
            f"\nSautiNexa is downloading {size} MB of speech models. You can use everything except "
            "listening meanwhile. Settings, at the top of the page, shows how far it is."
        )
    if sys.platform == "win32":
        # A computer that falls asleep would stop listening and turn the projector dark.
        ctypes.windll.kernel32.SetThreadExecutionState(KEEP_AWAKE)
    server = uvicorn.Server(
        uvicorn.Config(
            Front(app, settings.dashboard_dir),
            host="127.0.0.1",
            port=PORT,
            access_log=False,
            log_level="warning",
        )
    )
    threading.Thread(target=open_when_ready, args=(server,), daemon=True).start()
    server.run()


def show(problem: str) -> None:
    """In front of all other windows, because the black window is easily missed."""
    if sys.platform == "win32":
        warning_on_top = 0x30 | 0x10000 | 0x40000
        ctypes.windll.user32.MessageBoxW(None, problem, "SautiNexa did not start", warning_on_top)
    elif sys.stdin and sys.stdin.isatty():
        input("\nPress Enter to close this window.")


def main() -> int:
    if sys.platform == "win32":
        ctypes.windll.kernel32.SetConsoleTitleW("SautiNexa")
    try:
        start()
        return 0
    except KeyboardInterrupt:
        return 0
    except Problem as error:
        print(f"\n{error}")
        show(str(error))
        return 1
    except Exception as error:
        import traceback

        traceback.print_exc()
        print(f"\nSautiNexa could not start: {error}\nCopy this text when you ask for help.")
    if sys.stdin and sys.stdin.isatty():
        input("\nPress Enter to close this window.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
