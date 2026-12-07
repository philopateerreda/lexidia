"""Validated environment-backed application settings."""

from functools import lru_cache
from pathlib import Path
from typing import Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_DATA_DIR = PROJECT_ROOT / "data"
_DEFAULT_DATABASE_URL = f"sqlite:///{(_DEFAULT_DATA_DIR / 'db' / 'lexidia.db').as_posix()}"


class Settings(BaseSettings):
    """Contain every runtime setting loaded from the environment or `.env`."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    ENV: str = "dev"
    HOST: str = "127.0.0.1"
    PORT: int = Field(default=8000, ge=1, le=65535)
    DATABASE_URL: str = _DEFAULT_DATABASE_URL
    DATA_DIR: Path = _DEFAULT_DATA_DIR
    LLM_PROVIDER: str = "mock"
    LLM_BASE_URL: str = "http://127.0.0.1:11434/v1"
    LLM_API_KEY: SecretStr | None = None
    LLM_MODEL: str = "mock"
    LLM_FAST_MODEL: str | None = None
    LLM_SMART_MODEL: str | None = None
    LLM_TIMEOUT_SECONDS: float = Field(default=60.0, gt=0)
    LLM_MAX_TOKENS: int = Field(default=512, ge=1)
    IMAGE_PROVIDER: str = "placeholder"
    IMAGE_BASE_URL: str = ""
    IMAGE_API_KEY: SecretStr | None = None
    IMAGE_MODEL: str = ""
    SPACY_MODEL: str = "en_core_web_md"
    NLP_LAZY_LOAD: bool = False
    MAX_UPLOAD_MB: int = Field(default=5, ge=1)
    YOUGLISH_ENABLED: bool = True
    DAILY_NEW_CARD_LIMIT: int = Field(default=20, ge=1, le=500)
    CHAT_HISTORY_MESSAGES: int = Field(default=20, ge=2, le=100)
    TARGET_WORD_LIMIT: int = Field(default=20, ge=1, le=200)
    MASTERY_GAIN: float = Field(default=0.25, gt=0.0, le=1.0)
    IMPLICIT_REVIEW_COOLDOWN_HOURS: int = Field(default=12, ge=1, le=168)
    MEDIA_SUMMARY_WORD_BUDGET: int = Field(default=1200, ge=200, le=6000)

    @model_validator(mode="after")
    def default_model_tiers(self) -> Self:
        """Default both optional model tiers to the primary configured model."""
        self.LLM_FAST_MODEL = self.LLM_FAST_MODEL or self.LLM_MODEL
        self.LLM_SMART_MODEL = self.LLM_SMART_MODEL or self.LLM_MODEL
        return self

    def ensure_data_directories(self) -> None:
        """Create local writable data directories without creating database tables."""
        for name in ("raw", "seeds", "cache", "db", "uploads", "backups"):
            (self.DATA_DIR / name).mkdir(parents=True, exist_ok=True)

    @property
    def nltk_data_dir(self) -> Path:
        """Return the repository-local NLTK resource directory."""
        return self.DATA_DIR / "cache" / "nltk_data"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide validated settings instance."""
    return Settings()
