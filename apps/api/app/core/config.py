from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPOSITORY_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPOSITORY_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: str = Field(default="development", validation_alias=AliasChoices("ENVIRONMENT", "APP_ENV"))
    log_level: str = "INFO"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    desktop_mode: bool = Field(default=False, validation_alias="BLINKY_DESKTOP_MODE")
    desktop_api_token: str | None = Field(default=None, validation_alias="BLINKY_DESKTOP_TOKEN")
    database_url: str = "postgresql+psycopg://blinky:blinky_dev_only@localhost:5432/blinky"
    ollama_base_url: str = "http://localhost:11434"
    uploads_directory: str = Field(default="./local-data", validation_alias=AliasChoices("UPLOADS_DIRECTORY", "LOCAL_STORAGE_PATH"))
    max_upload_size_bytes: int = 20 * 1024 * 1024

    @field_validator("environment")
    @classmethod
    def validate_environment(cls, value: str) -> str:
        allowed = {"development", "test", "production"}
        if value not in allowed:
            raise ValueError(f"APP_ENV must be one of: {', '.join(sorted(allowed))}")
        return value

    @field_validator("max_upload_size_bytes")
    @classmethod
    def validate_upload_limit(cls, value: int) -> int:
        if not 1 <= value <= 100 * 1024 * 1024:
            raise ValueError("MAX_UPLOAD_SIZE_BYTES must be between 1 byte and 100 MiB")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
