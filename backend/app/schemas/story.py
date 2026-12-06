"""Story-generation request and honest target-validation response schemas."""

from pydantic import BaseModel, Field, field_validator

from backend.app.schemas.dictionary import WordResponse


class StoryRequest(BaseModel):
    """Validate genre, automatic selection count, and optional owned word IDs."""

    genre: str = Field(min_length=1, max_length=60)
    word_count: int = Field(default=8, ge=1, le=30)
    word_ids: list[int] | None = Field(default=None, max_length=30)

    @field_validator("genre")
    @classmethod
    def genre_must_be_visible(cls, value: str) -> str:
        """Reject whitespace-only genres and normalize surrounding whitespace."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Genre must not be blank.")
        return cleaned

    @field_validator("word_ids")
    @classmethod
    def ids_must_be_positive(cls, value: list[int] | None) -> list[int] | None:
        """Reject invalid database identifiers while preserving user selection order."""
        if value is not None and any(item < 1 for item in value):
            raise ValueError("Word IDs must be positive integers.")
        return value


class StoryResponse(BaseModel):
    """Return generated prose, selected deck data, and actual NLP validation results."""

    story: str
    genre: str
    words: list[WordResponse]
    found: list[str]
    missing: list[str]
    attempts: int = Field(ge=1, le=2)
