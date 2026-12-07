"""Typed schemas for P3a subtitle/text media imports and candidate words."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class MediaWordResponse(BaseModel):
    """Serialize one i+1 scored media candidate word with context and deck flag."""

    id: int
    lemma: str
    pos: str | None
    count_in_media: int
    zipf_score: float
    cefr_level: str | None
    score: float
    context_sentence: str | None
    definition: str | None
    rank: int
    in_deck: bool = False


class MediaSummary(BaseModel):
    """Structured smart-tier summary persisted on an imported media source."""

    synopsis: str
    themes: list[str]
    tone: str
    key_characters: list[str]


class MediaSourceSummary(BaseModel):
    """Summarize one stored media import for the previous-imports list."""

    id: int
    title: str
    kind: Literal["film", "episode", "text", "article"]
    original_filename: str
    encoding: str
    word_count: int
    extracted_words_count: int
    summary: MediaSummary | None = None
    created_at: datetime


class MediaSourceDetail(MediaSourceSummary):
    """Return one media import and its top scored vocabulary words."""

    words: list[MediaWordResponse]


class MediaListResponse(BaseModel):
    """Return newest-first owned media imports."""

    items: list[MediaSourceSummary]


class MediaAddWordsRequest(BaseModel):
    """Validate selected lemmas or word IDs to save to the vocabulary spine."""

    word_ids: list[int] = Field(default_factory=list, max_length=200)
    lemmas: list[str] = Field(default_factory=list, max_length=200)


class MediaAddWordsResponse(BaseModel):
    """Report how many selected media words were newly saved vs already in deck."""

    added: int
    skipped: int
    lemmas: list[str]
