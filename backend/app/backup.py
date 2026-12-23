"""Backup copies of everything in the database, and putting one back.

A backup is one zip file. It holds the database, without the text of the Bibles, because that comes
with SautiNexa, and a short description. The words are not encrypted.

Run without the dashboard, from the backend folder:
    python -m app.backup auto       makes a backup if there is none from today
    python -m app.backup restore    lists the backups and asks which one to put back
"""

import hashlib
import json
import os
import re
import socket
import sqlite3
import sys
import tempfile
import zipfile
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, get_args

from alembic import command
from alembic.script import ScriptDirectory
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

from app.config import APP_VERSION, HOW_TO_RESTORE, Settings
from app.database import alembic_config, applied_revision, build_engine, latest_revision
from app.models import LOCAL_TABLES
from app.scripture.bible import load_bibles

# Why a backup was made. "before-restore" is the copy of what a restore replaced, and "before-sync"
# is from just before a church was connected to its online copy.
Kind = Literal["manual", "auto", "before-restore", "before-sync", "added"]
NAME = re.compile(rf"sautinexa-({'|'.join(get_args(Kind))})-(\d{{8}}-\d{{6}})(-\d+)?\.zip")
# Older ones are deleted. Backups that a person made or added are always kept.
KEEP = {"auto": 14, "before-restore": 5, "before-sync": 5}
DATABASE, DESCRIPTION = "sautinexa.db", "backup.json"
FORMAT = 1
MAX_DATABASE_BYTES = 2_000_000_000
COUNTED = {
    "churches": "churches",
    "services": "services",
    "lines": "transcript_segments",
}


class BackupError(Exception):
    """A problem, explained for the operator."""


class DamagedDatabase(BackupError):
    """SautiNexa's own data file cannot be read."""


@dataclass(frozen=True)
class Backup:
    name: str
    kind: Kind
    made_at: datetime
    size: int  # bytes
    app_version: str
    churches: int
    services: int
    lines: int


def database_file(settings: Settings) -> Path:
    url = make_url(settings.database_url)
    if url.get_backend_name() != "sqlite" or not url.database:
        raise BackupError("Backups work only with the database on this computer.")
    return Path(url.database)


def describe(path: Path) -> tuple[Backup, dict]:
    """Reads the description inside a backup file, without opening its database."""
    try:
        with zipfile.ZipFile(path) as archive:
            if sorted(archive.namelist()) != sorted([DATABASE, DESCRIPTION]):
                raise ValueError("it holds other files")
            if archive.getinfo(DESCRIPTION).file_size > 10_000:
                raise ValueError("its description is too long")
            about = json.loads(archive.read(DESCRIPTION))
        if about["format"] != FORMAT:
            raise BackupError("This backup is from a newer SautiNexa. Update SautiNexa first.")
        made_at = datetime.fromisoformat(about["made_at"])
        if made_at.tzinfo is None:
            raise ValueError("its time has no time zone")
        matched = NAME.fullmatch(path.name)
        backup = Backup(
            name=path.name,
            kind=matched[1] if matched else "added",
            made_at=made_at,
            size=path.stat().st_size,
            app_version=str(about["app_version"]),
            **{key: int(about[key]) for key in COUNTED},
        )
        return backup, about
    except BackupError:
        raise
    except (OSError, zipfile.BadZipFile, ValueError, KeyError, TypeError, RuntimeError) as error:
        raise BackupError("This file is not a SautiNexa backup, or it is damaged.") from error


def list_backups(settings: Settings) -> list[Backup]:
    """Newest first. Files that cannot be read are left out."""
    found = []
    for path in settings.backups_dir.glob("sautinexa-*.zip"):
        if NAME.fullmatch(path.name):
            try:
                found.append(describe(path)[0])
            except BackupError:
                continue
    return sorted(found, key=lambda backup: (backup.made_at, backup.name), reverse=True)


def find_backup(settings: Settings, name: str) -> Path:
    path = settings.backups_dir / name
    if not NAME.fullmatch(name) or not path.is_file():
        raise BackupError("This backup is no longer in the folder.")
    return path


@contextmanager
def working_folder(settings: Settings) -> Iterator[Path]:
    """A temporary folder beside the backups, so the finished file can be renamed into place."""
    try:
        settings.backups_dir.mkdir(parents=True, exist_ok=True)
        # Windows can hold a file for a moment after it is closed. Leftovers do no harm.
        with tempfile.TemporaryDirectory(
            dir=settings.backups_dir, prefix="working-", ignore_cleanup_errors=True
        ) as folder:
            yield Path(folder)
    except OSError as error:
        raise BackupError(
            f"The backup folder cannot be used: {error}. Check that the disk is not full."
        ) from error


def new_name(settings: Settings, kind: Kind) -> Path:
    stem = f"sautinexa-{kind}-{datetime.now():%Y%m%d-%H%M%S}"
    path, number = settings.backups_dir / f"{stem}.zip", 2
    while path.exists():
        path, number = settings.backups_dir / f"{stem}-{number}.zip", number + 1
    return path


def has_table(database: sqlite3.Connection, name: str) -> bool:
    query = "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?"
    return database.execute(query, (name,)).fetchone() is not None


def count(database: sqlite3.Connection) -> dict[str, int]:
    return {
        key: database.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        if has_table(database, table)
        else 0
        for key, table in COUNTED.items()
    }


def make_backup(settings: Settings, kind: Kind) -> Backup:
    """Safe while SautiNexa is running, and while it is listening."""
    source = database_file(settings)
    if not source.is_file():
        raise BackupError("There is no data to back up yet.")
    with working_folder(settings) as folder:
        copy = folder / DATABASE
        try:
            with closing(sqlite3.connect(source)) as live, closing(sqlite3.connect(copy)) as saved:
                live.backup(saved)
                saved.execute("PRAGMA journal_mode = DELETE")  # everything in one file
                if saved.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise sqlite3.DatabaseError("the check failed")
                if has_table(saved, "bible_verses"):
                    saved.execute("DELETE FROM bible_verses")
                    # An empty version makes SautiNexa load the text again after a restore.
                    saved.execute("UPDATE bible_translations SET version = ''")
                # After a restore, everything must be compared with the online copy again.
                # Accounts belong to this computer, so passwords never leave it in a backup.
                for table in ("sync_links", "sync_rows", "sync_conflicts", *LOCAL_TABLES):
                    if has_table(saved, table):
                        saved.execute(f"DELETE FROM {table}")
                saved.commit()
                saved.execute("VACUUM")
                counts = count(saved)
        except sqlite3.OperationalError as error:
            raise BackupError(f"The backup could not be made: {error}.") from error
        except sqlite3.DatabaseError as error:
            raise DamagedDatabase(
                "SautiNexa's data file is damaged, so it was not backed up. Close SautiNexa, "
                f"then {HOW_TO_RESTORE} to go back to an earlier backup."
            ) from error
        with copy.open("rb") as file:
            sha256 = hashlib.file_digest(file, "sha256").hexdigest()
        about = {
            "format": FORMAT,
            "made_at": datetime.now(UTC).isoformat(),
            "app_version": APP_VERSION,
            "sha256": sha256,
            **counts,
        }
        packed = folder / "backup.zip"
        with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(DESCRIPTION, json.dumps(about, indent=2))
            archive.write(copy, DATABASE)
        target = new_name(settings, kind)
        packed.replace(target)
    tidy(settings)
    return describe(target)[0]


def tidy(settings: Settings) -> None:
    backups = list_backups(settings)
    for kind, most in KEEP.items():
        for old in [backup for backup in backups if backup.kind == kind][most:]:
            (settings.backups_dir / old.name).unlink(missing_ok=True)


def add_backup(settings: Settings, file: Path) -> Backup:
    """Takes in a backup from somewhere else, such as a USB drive, after checking all of it."""
    with working_folder(settings) as folder:
        unpack(file, folder)
        target = new_name(settings, "added")
        file.replace(target)
    return describe(target)[0]


def unpack(file: Path, folder: Path) -> Path:
    """Takes the database out of a backup, and checks that it is complete and safe to use."""
    _, about = describe(file)
    target = folder / DATABASE
    digest, size = hashlib.sha256(), 0
    try:
        with zipfile.ZipFile(file) as archive, archive.open(DATABASE) as source:
            with target.open("wb") as copy:
                while block := source.read(1 << 20):
                    size += len(block)
                    if size > MAX_DATABASE_BYTES:
                        raise BackupError("This backup is too large to be from SautiNexa.")
                    digest.update(block)
                    copy.write(block)
    except (zipfile.BadZipFile, EOFError, ValueError, RuntimeError) as error:
        raise BackupError("This backup is damaged. Use another one.") from error
    if digest.hexdigest() != about.get("sha256"):
        raise BackupError("This backup is damaged. Use another one.")

    known = {
        script.revision for script in ScriptDirectory.from_config(alembic_config()).walk_revisions()
    }
    try:
        with closing(sqlite3.connect(target)) as database:
            database.execute("PRAGMA trusted_schema = OFF")
            # SautiNexa never makes these. In a strange file they could run by themselves.
            query = "SELECT count(*) FROM sqlite_master WHERE type IN ('trigger', 'view')"
            if database.execute(query).fetchone()[0]:
                raise BackupError("This file was not made by SautiNexa.")
            sound = database.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            if not sound or database.execute("PRAGMA foreign_key_check").fetchone():
                raise BackupError("This backup is damaged. Use another one.")
            if not has_table(database, "alembic_version"):
                raise BackupError("This file was not made by SautiNexa.")
            revision = database.execute("SELECT version_num FROM alembic_version").fetchone()
    except sqlite3.DatabaseError as error:
        raise BackupError("This backup is damaged. Use another one.") from error
    if not revision or revision[0] not in known:
        raise BackupError("This backup is from a newer SautiNexa. Update SautiNexa first.")
    return target


def restore(settings: Settings, name: str) -> Backup | None:
    """Replaces everything in the database with a backup.

    Returns the backup that was made of the earlier data, or None if there was nothing to keep.
    Everything is prepared in a separate file first, so a problem leaves the data as it was.
    """
    live = database_file(settings)
    with working_folder(settings) as folder:
        ready = unpack(find_backup(settings, name), folder)
        url = f"sqlite:///{ready.as_posix()}"
        engine = build_engine(url)
        try:
            command.upgrade(alembic_config(url), "head")
            load_bibles(engine, settings.bibles_dir)
            if applied_revision(engine) != latest_revision():
                raise BackupError("This backup could not be updated to this version.")
        except (SQLAlchemyError, ValueError, KeyError) as error:
            raise BackupError(f"This backup could not be prepared: {error}") from error
        finally:
            engine.dispose()

        try:
            before = make_backup(settings, "before-restore") if live.is_file() else None
        except DamagedDatabase:
            before = None
            set_aside(live)
        live.parent.mkdir(parents=True, exist_ok=True)
        try:
            keep_accounts(live, ready)
            with closing(sqlite3.connect(ready)) as source:
                with closing(sqlite3.connect(live, timeout=30)) as target:
                    # One step for everyone else: they see all of the old data, or all of the new.
                    source.backup(target)
        except sqlite3.Error as error:
            raise BackupError(f"The data could not be replaced: {error}. Try again.") from error
    return before


def keep_accounts(live: Path, ready: Path) -> None:
    """The people who can sign in stay as they are now. Whatever the backup says is ignored."""
    with closing(sqlite3.connect(ready)) as target:
        for table in reversed(LOCAL_TABLES):
            target.execute(f"DELETE FROM {table}")
        target.commit()
        if not live.is_file():
            return
        target.execute("ATTACH DATABASE ? AS now", (str(live),))
        for table in LOCAL_TABLES:
            new = [row[1] for row in target.execute(f"PRAGMA main.table_info({table})")]
            old = {row[1] for row in target.execute(f"PRAGMA now.table_info({table})")}
            if old:  # an older version had no accounts
                names = ", ".join(f'"{name}"' for name in new if name in old)
                target.execute(
                    f"INSERT INTO main.{table} ({names}) SELECT {names} FROM now.{table}"
                )
        target.commit()


def set_aside(live: Path) -> None:
    """Keeps a damaged data file under another name. Somebody may still rescue words from it."""
    stamp = f"{datetime.now():%Y%m%d-%H%M%S}"
    for ending in ("", "-wal", "-shm"):
        part = live.with_name(live.name + ending)
        if part.exists():
            try:
                os.replace(part, live.with_name(f"damaged-{stamp}-{live.name}{ending}"))
            except OSError as error:
                raise BackupError(
                    f"The data file is damaged. Close SautiNexa, then {HOW_TO_RESTORE}."
                ) from error


def backup_today(settings: Settings) -> Backup | None:
    """Makes the day's automatic backup, unless it exists or there is nothing to keep.

    Before an update changes the database, it always makes one.
    """
    live = database_file(settings)
    if not live.is_file():
        return None
    try:
        with closing(sqlite3.connect(live)) as database:
            if not count(database)["churches"]:
                return None
            current = database.execute("SELECT version_num FROM alembic_version").fetchone()
    except sqlite3.DatabaseError:
        current = None  # make_backup explains the problem
    today = datetime.now().astimezone().date()
    if current and current[0] == latest_revision():
        for backup in list_backups(settings):
            if backup.kind == "auto" and backup.made_at.astimezone().date() == today:
                return None
    return make_backup(settings, "auto")


def choose(settings: Settings) -> int:
    backups = list_backups(settings)
    print(f"Backups in {settings.backups_dir}:\n")
    if not backups:
        print("There are none. To use one from a USB drive, copy it into that folder.")
        return 1
    for number, backup in enumerate(backups, 1):
        print(
            f"{number:>3}. {backup.made_at.astimezone():%d %B %Y, %H:%M}  "
            f"Churches: {backup.churches}, services: {backup.services}, "
            f"transcript lines: {backup.lines} ({backup.kind})"
        )
    print("\nA restore replaces everything in SautiNexa. What is there now is backed up first.")
    answer = input("Type the number of a backup, or press Enter to stop: ").strip()
    if not answer:
        print("Nothing was changed.")
        return 0
    if not answer.isdecimal() or not 1 <= int(answer) <= len(backups):
        print("That number is not in the list. Nothing was changed.")
        return 1
    print("Restoring. This can take a minute...", flush=True)
    restore(settings, backups[int(answer) - 1].name)
    print("The backup was restored. Start SautiNexa again.")
    return 0


def main(arguments: list[str]) -> int:
    settings = Settings()
    try:
        if arguments == ["restore"]:
            with socket.socket() as probe:
                if probe.connect_ex(("127.0.0.1", 5173)) == 0:
                    print("SautiNexa is running. Close its black window first, then try again.")
                    return 1
            return choose(settings)
        if arguments == ["auto"]:
            made = backup_today(settings)
            print(f"Saved {settings.backups_dir / made.name}" if made else "Nothing new to save.")
            return 0
    except DamagedDatabase as error:
        print(error)
        return 2
    except BackupError as error:
        print(error)
        return 1
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
