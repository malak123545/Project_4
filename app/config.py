"""Configuration lue dans les variables d'environnement (ou un fichier .env local, jamais versionné)."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    app_env: str = "dev"
    database_url: SecretStr | None = None
    api_key: SecretStr | None = None
    model_path: Path = PROJECT_ROOT / "models" / "model.joblib"


@lru_cache
def get_settings():
    return Settings()
