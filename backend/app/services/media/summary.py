"""Evenly spaced chunk condensation and smart-tier media theme summarization."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.constants import DEFAULT_USER_ID
from backend.app.core.database import write_transaction
from backend.app.core.errors import NotFoundError
from backend.app.llm.service import LLMService
from backend.app.models.media import MediaSource
from backend.app.schemas.media import MediaSourceDetail, MediaSummary
from backend.app.services.media.service import get_media_source


def condense_media_text(text: str, word_budget: int) -> str:
    """Sample evenly spaced chunks across the full transcript within word_budget."""
    words = text.split()
    if len(words) <= word_budget:
        return text
    chunk_count = 5
    per_chunk = max(20, word_budget // chunk_count)
    if per_chunk * chunk_count >= len(words):
        return " ".join(words[:word_budget])
    step = max(1, (len(words) - per_chunk) // (chunk_count - 1))
    slices: list[str] = []
    for idx in range(chunk_count):
        start = min(idx * step, len(words) - per_chunk)
        slices.append(" ".join(words[start : start + per_chunk]))
    return "\n...\n".join(slices)


def summarize_media_source(
    session: Session,
    media_id: int,
    llm_service: LLMService,
    word_budget: int,
    user_id: int = DEFAULT_USER_ID,
) -> MediaSourceDetail:
    """Condense transcript, generate smart-tier JSON summary, and persist it."""
    media = session.scalar(
        select(MediaSource).where(MediaSource.id == media_id, MediaSource.user_id == user_id)
    )
    if media is None:
        raise NotFoundError("The imported media source does not exist.")
    excerpt = condense_media_text(media.cleaned_text, word_budget)
    title = media.title
    kind = media.kind
    session.rollback()
    summary = llm_service.complete_json(
        "media_summary",
        MediaSummary,
        tier="smart",
        title=title,
        kind=kind,
        excerpt=excerpt,
    )
    with write_transaction(session):
        owned = session.scalar(
            select(MediaSource).where(MediaSource.id == media_id, MediaSource.user_id == user_id)
        )
        if owned is None:
            raise NotFoundError("The imported media source does not exist.")
        owned.summary = summary.model_dump()
        session.flush()
    return get_media_source(session, media_id, user_id)
