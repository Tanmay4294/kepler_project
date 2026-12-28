from pathlib import Path

from pydantic import Field, PositiveInt, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_FILES = 5
MAX_PAGES = 30
MAX_IMAGE_EDGE = 8000
MAX_IMAGE_PIXELS = 20_000_000
MAX_OCR_EDGE = 3500
MAX_OCR_PIXELS = 10_000_000
OCR_PAGE_TIMEOUT = 15.0
OCR_DOCUMENT_TIMEOUT = 90.0


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="FORMGUARD_",
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_path: Path = Path(".formguard/formguard.sqlite3")
    storage_dir: Path = Path(".formguard/uploads")
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    session_ttl_seconds: PositiveInt = 86400
    cleanup_interval_seconds: PositiveInt = 60
    tesseract_cmd: str | None = Field(default=None, validation_alias="TESSERACT_CMD")
    rulepack_path: Path = Path("backend/rulepacks/pm-usp-csss-2026-27.yaml")
    rate_limit_enabled: bool = True
    trust_proxy_headers: bool = False

    @field_validator("database_path", "storage_dir", "rulepack_path", mode="after")
    @classmethod
    def resolve_path(cls, path: Path) -> Path:
        return (PROJECT_ROOT / path).resolve()
