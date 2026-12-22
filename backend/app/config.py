"""Application settings, read from environment variables or backend/.env."""

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
APP_VERSION = "0.4.1"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SAUTINEXA_", env_file=BACKEND_DIR / ".env")

    database_url: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'sautinexa.db').as_posix()}"
    # Kept apart from your data, because the models are large and can be downloaded again.
    models_dir: Path = BACKEND_DIR / "models"
    # "base" is quick. "small" makes fewer mistakes but needs a faster computer.
    english_model: Literal["base", "small"] = "base"
    # The Bibles that come with SautiNexa. bibles.json lists them.
    bibles_dir: Path = BACKEND_DIR / "app" / "scripture" / "bibles"
