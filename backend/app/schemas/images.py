"""Typed schemas for cached editable AI dictionary images."""

from datetime import datetime

from pydantic import BaseModel, Field


class WordImageGenerateRequest(BaseModel):
    """Validate an optional learner-edited image prompt."""

    prompt: str | None = Field(default=None, max_length=600)


class WordImageResponse(BaseModel):
    """Serialize one cached word illustration with its serving URL."""

    id: int
    lemma: str
    prompt: str
    provider: str
    content_type: str
    url: str
    created_at: datetime


class WordImagesResponse(BaseModel):
    """Return cached images, default prompt, provider mode, and chosen image ID."""

    lemma: str
    default_prompt: str
    chosen_image_id: int | None
    provider: str
    items: list[WordImageResponse]


class WordImageGenerateResponse(BaseModel):
    """Return the newly generated or cache-hit image and current selection state."""

    image: WordImageResponse
    cached: bool
    chosen_image_id: int | None
