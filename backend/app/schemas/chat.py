"""Typed chat session, message, history, and provider-response contracts."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatSessionCreate(BaseModel):
    """Validate free or media-grounded chat session creation."""

    title: str | None = Field(default=None, max_length=200)
    mode: Literal["free", "media"] = "free"
    character_id: int | None = None
    media_source_id: int | None = None


class ChatSessionCharacterUpdate(BaseModel):
    """Change the active character persona attached to an owned chat session."""

    character_id: int | None = None


class ChatMessageCreate(BaseModel):
    """Validate one non-empty learner message with a bounded prompt size."""

    content: str = Field(min_length=1, max_length=8000)


class ChatMessageResponse(BaseModel):
    """Serialize one persisted chat message and task metadata."""

    id: int
    session_id: int
    role: Literal["user", "assistant"]
    content: str
    meta: dict[str, Any]
    created_at: datetime


class ChatSessionSummary(BaseModel):
    """Summarize an owned conversation for lists and page headings."""

    id: int
    title: str
    mode: str
    character_id: int | None = None
    character_name: str | None = None
    character_voice_uri: str | None = None
    character_voice_lang: str | None = None
    character_voice_rate: float | None = None
    media_source_id: int | None = None
    media_title: str | None = None
    created_at: datetime
    message_count: int


class ChatSessionListResponse(BaseModel):
    """Return newest-first owned chat sessions."""

    items: list[ChatSessionSummary]


class ChatSessionDetail(ChatSessionSummary):
    """Return a conversation with its complete chronological persisted thread."""

    messages: list[ChatMessageResponse]


class ChatMessageExchange(BaseModel):
    """Return both atomically persisted messages after a successful completion."""

    session: ChatSessionSummary
    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse


class SuggestionItem(BaseModel):
    """Represent one suggested vocabulary item with a short contextual hint."""

    word_id: int
    lemma: str
    pos: str | None
    cefr_level: str | None
    is_target: bool
    mastery_weight: float
    hint: str


class SuggestionResponse(BaseModel):
    """Return LLM-ranked or deterministic fallback vocabulary suggestions for chat."""

    session_id: int
    source: Literal["llm", "fallback", "empty"]
    items: list[SuggestionItem]
