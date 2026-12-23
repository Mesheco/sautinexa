"""Application settings, read from environment variables or backend/.env."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
APP_VERSION = "0.10.0"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SAUTINEXA_", env_file=BACKEND_DIR / ".env", extra="ignore"
    )

    database_url: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'sautinexa.db').as_posix()}"
    # Kept apart from your data, because the models are large and can be downloaded again.
    models_dir: Path = BACKEND_DIR / "models"
    # Outside the program's folder, so that deleting or replacing SautiNexa keeps the backups.
    # Not in Documents, because Windows often copies that folder to OneDrive.
    backups_dir: Path = Path.home() / "SautiNexa Backups"
    # The Bibles that come with SautiNexa. bibles.json lists them.
    bibles_dir: Path = BACKEND_DIR / "app" / "scripture" / "bibles"
    # Where phones and other computers on the same Wi-Fi connect, when you allow it in Settings.
    network_port: int = 8443
    # The dashboard as setup.ps1 builds it, for those phones and computers.
    dashboard_dir: Path = BACKEND_DIR.parent / "frontend" / "dist"
