"""Typed character profile and CRUD request/response schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class CharacterProfile(BaseModel):
    """Validate structured persona and browser TTS preferences for a character."""

    role: str = Field(min_length=2, max_length=120)
    personality: str = Field(min_length=2, max_length=400)
    speaking_style: str = Field(min_length=2, max_length=300)
    correction_style: Literal["gentle", "balanced", "direct"] = "balanced"
    sample_greeting: str = Field(min_length=1, max_length=300)
    voice_uri: str | None = Field(default=None, max_length=200)
    voice_lang: str = Field(default="en-US", min_length=2, max_length=30)
    voice_rate: float = Field(default=1.0, ge=0.5, le=2.0)


class CharacterCreateRequest(BaseModel):
    """Validate creation of a custom learner character."""

    name: str = Field(min_length=1, max_length=100)
    profile: CharacterProfile


class CharacterUpdateRequest(BaseModel):
    """Validate updates to a custom learner character."""

    name: str = Field(min_length=1, max_length=100)
    profile: CharacterProfile


class CharacterResponse(BaseModel):
    """Serialize a built-in or custom chat character."""

    id: int
    name: str
    is_builtin: bool
    profile: CharacterProfile
    created_at: datetime


class CharacterListResponse(BaseModel):
    """Return all built-in and owned custom characters."""

    items: list[CharacterResponse]
