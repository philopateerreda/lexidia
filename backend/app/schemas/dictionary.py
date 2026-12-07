"""Typed dictionary lookup, learner-word, and review API schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DictionaryDefinition(BaseModel):
    """Serialize one dictionary definition and its lexical metadata."""

    id: int
    headword: str
    pos: str | None
    definition: str
    ipa: str | None
    cefr_level: str | None
    cefr_is_approximate: bool
    zipf_score: float | None
    example_sentence: str | None
    collocations: list[str]
    source: str


class DictionarySearchResponse(BaseModel):
    """Return ranked matches for a dictionary query."""

    query: str
    results: list[DictionaryDefinition]


class DictionaryLookupResponse(BaseModel):
    """Group definitions and deck metadata for a normalized word or phrase."""

    query: str
    lemma: str
    found: bool
    definitions: list[DictionaryDefinition]
    in_deck: bool
    user_word_id: int | None
    status: str | None
    is_target: bool
    mastery_weight: float = 0.0
    last_used_at: datetime | None = None
    context_sentence: str | None = None
    due: datetime | None


class WordAddRequest(BaseModel):
    """Validate a captured word or phrase saved to the local deck."""

    lemma: str = Field(min_length=1, max_length=255)
    dictionary_entry_id: int | None = None
    pos: str | None = Field(default=None, max_length=40)
    source: Literal["chat", "story", "calibration", "srt", "manual"] = "manual"
    source_ref_id: int | None = None
    context_sentence: str | None = Field(default=None, max_length=5000)


class WordResponse(BaseModel):
    """Serialize one vocabulary-spine row and its primary definition metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    lemma: str
    dictionary_entry_id: int | None
    pos: str | None
    status: str
    source: str
    source_ref_id: int | None
    context_sentence: str | None
    is_target: bool
    mastery_weight: float
    last_used_at: datetime | None = None
    due: datetime | None
    state: int | None
    last_review: datetime | None
    created_at: datetime
    definition: str | None
    cefr_level: str | None
    ipa: str | None


class WordAddResponse(BaseModel):
    """Report whether an idempotent add created a new spine row."""

    word: WordResponse
    created: bool


class WordListResponse(BaseModel):
    """Return one searchable vocabulary page and pagination metadata."""

    items: list[WordResponse]
    total: int
    page: int
    page_size: int
    pages: int


class WordStatusRequest(BaseModel):
    """Validate a learner-controlled vocabulary status transition."""

    status: Literal["learning", "known", "ignored"]


class WordTargetRequest(BaseModel):
    """Toggle whether a learning word is pinned as an active chat target."""

    is_target: bool


class ReviewStats(BaseModel):
    """Summarize deck size, availability, and today's new-card allowance."""

    total: int
    learning: int
    known: int
    ignored: int
    due: int
    reviewed_today: int
    new_reviewed_today: int
    daily_new_limit: int
    new_remaining: int


class ReviewCard(BaseModel):
    """Provide cloze source material and real FSRS rating previews."""

    user_word_id: int
    lemma: str
    pos: str | None
    definition: str | None
    example_sentence: str | None
    context_sentence: str | None
    cefr_level: str | None
    ipa: str | None
    due: datetime
    intervals: dict[str, str]


class ReviewQueueResponse(BaseModel):
    """Return the currently available due cards and review counters."""

    items: list[ReviewCard]
    total_available: int
    stats: ReviewStats


class ReviewRequest(BaseModel):
    """Validate the four FSRS ratings Again, Hard, Good, and Easy."""

    rating: int = Field(ge=1, le=4)


class ReviewResponse(BaseModel):
    """Return the updated word and counters after persistent FSRS review."""

    word: WordResponse
    stats: ReviewStats
