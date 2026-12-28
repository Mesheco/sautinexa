"""Application settings, read from environment variables or a file named .env beside your data."""

import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
APP_VERSION = "0.18.0"
# The Windows installer adds this file. Installed, the program's folder is replaced by each update,
# so everything that must stay is in another folder.
INSTALLED = (BACKEND_DIR / "installed.txt").is_file()


def own_folder() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    return (Path(local) if local else Path.home() / ".local" / "share") / "SautiNexa"


DATA_DIR = own_folder() if INSTALLED else BACKEND_DIR / "data"
MODELS_DIR = own_folder() / "models" if INSTALLED else BACKEND_DIR / "models"

# What to tell the operator, because an installed SautiNexa has no scripts to run.
HOW_TO_REPAIR = "run the installer again" if INSTALLED else "run .\\scripts\\setup.ps1"
HOW_TO_RESTORE = (
    'open "Restore a SautiNexa backup" in the Start menu'
    if INSTALLED
    else "run .\\scripts\\restore.ps1"
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SAUTINEXA_",
        env_file=(DATA_DIR if INSTALLED else BACKEND_DIR) / ".env",
        extra="ignore",
    )

    database_url: str = f"sqlite:///{(DATA_DIR / 'sautinexa.db').as_posix()}"
    # Kept apart from your data, because the models are large and can be downloaded again.
    models_dir: Path = MODELS_DIR
    # Outside the program's folder, so that deleting or replacing SautiNexa keeps the backups.
    # Not in Documents, because Windows often copies that folder to OneDrive.
    backups_dir: Path = Path.home() / "SautiNexa Backups"
    # The Bibles that come with SautiNexa. bibles.json lists them.
    bibles_dir: Path = BACKEND_DIR / "app" / "scripture" / "bibles"
    # Where phones and other computers on the same Wi-Fi connect, when you allow it in Settings.
    network_port: int = 8443
    # The finished dashboard, made by setup.ps1 or the installer.
    dashboard_dir: Path = BACKEND_DIR.parent / "frontend" / "dist"
