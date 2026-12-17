from pathlib import Path

from pydantic import PositiveInt, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_FILES = 5
MAX_PAGES = 30


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="FORMGUARD_",
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_path: Path = Path(".formguard/formguard.sqlite3")
    storage_dir: Path = Path(".formguard/uploads")
    cors_origins: list[str] = ["http://localhost:5173"]
    session_ttl_seconds: PositiveInt = 86400
    cleanup_interval_seconds: PositiveInt = 60

    @field_validator("database_path", "storage_dir", mode="after")
    @classmethod
    def resolve_path(cls, path: Path) -> Path:
        return (PROJECT_ROOT / path).resolve()
