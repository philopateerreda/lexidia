"""Silent background learner-message fault analysis and mastery penalty application."""

import logging

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

import backend.app.core.database as database
from backend.app.core.constants import (
    DEFAULT_USER_ID,
    ERROR_CATEGORY_VALUES,
    FAULT_MIN_MESSAGE_CHARS,
    FAULT_MIN_MESSAGE_WORDS,
)
from backend.app.core.database import write_transaction
from backend.app.core.errors import ExternalServiceError
from backend.app.llm.service import LLMService
from backend.app.models.chat import ChatMessage, ChatSession
from backend.app.models.faults import ErrorLog
from backend.app.models.word import UserWord
from backend.app.nlp.analyzer import lemmatize_word, normalize_phrase
from backend.app.schemas.faults import DetectedFaultItem, FaultAnalysisResult
from backend.app.services.faults.stats import (
    apply_message_fault_outcomes,
    compute_mastery_penalty,
)

logger = logging.getLogger(__name__)


def should_analyze_message(content: str) -> bool:
    """Skip trivial greetings or single-word replies before calling fault analysis."""
    cleaned = " ".join(content.split()).strip()
    return (
        len(cleaned) >= FAULT_MIN_MESSAGE_CHARS and len(cleaned.split()) >= FAULT_MIN_MESSAGE_WORDS
    )


def _recent_context(session: Session, message: ChatMessage) -> str:
    rows = list(
        session.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == message.session_id, ChatMessage.id < message.id)
            .order_by(desc(ChatMessage.id))
            .limit(4)
        )
    )
    return "\n".join(f"{row.role}: {row.content[:200]}" for row in reversed(rows)) or "(none)"


def _match_user_word(session: Session, user_id: int, raw_lemma: str | None) -> UserWord | None:
    if not raw_lemma:
        return None
    cleaned = " ".join(raw_lemma.lower().split()).strip()
    if not cleaned:
        return None
    normalized = normalize_phrase(cleaned) if " " in cleaned else lemmatize_word(cleaned)
    for candidate in dict.fromkeys((normalized, cleaned)):
        word = session.scalar(
            select(UserWord).where(UserWord.user_id == user_id, UserWord.lemma == candidate)
        )
        if word is not None:
            return word
    return None


def _persist_faults(
    session: Session,
    message_id: int,
    source_sentence: str,
    user_id: int,
    items: list[DetectedFaultItem],
) -> int:
    if session.in_transaction():
        session.rollback()
    detected_categories: list[str] = []
    with write_transaction(session):
        existing = session.scalar(select(ErrorLog.id).where(ErrorLog.chat_message_id == message_id))
        if existing is not None:
            return 0
        for item in items:
            matched_word = _match_user_word(session, user_id, item.related_lemma)
            if matched_word is not None:
                matched_word.mastery_weight = compute_mastery_penalty(matched_word.mastery_weight)
            related = matched_word.lemma if matched_word is not None else item.related_lemma
            session.add(
                ErrorLog(
                    user_id=user_id,
                    chat_message_id=message_id,
                    category=item.category.value,
                    original_span=item.original_span.strip(),
                    correction=item.correction.strip(),
                    explanation=item.explanation.strip(),
                    source_sentence=source_sentence,
                    related_lemma=related.lower().strip() if related else None,
                    user_word_id=matched_word.id if matched_word is not None else None,
                )
            )
            detected_categories.append(item.category.value)
        apply_message_fault_outcomes(session, user_id, detected_categories)
    return len(detected_categories)


def analyze_user_message(
    session: Session,
    message_id: int,
    user_id: int,
    llm_service: LLMService,
) -> int:
    """Analyze one stored user chat message and persist detected faults, penalties, and streaks."""
    message = session.scalar(
        select(ChatMessage)
        .join(ChatSession, ChatSession.id == ChatMessage.session_id)
        .where(
            ChatMessage.id == message_id,
            ChatSession.user_id == user_id,
            ChatMessage.role == "user",
        )
    )
    if message is None or not should_analyze_message(message.content):
        return 0
    content = message.content
    context = _recent_context(session, message)
    session.rollback()
    parsed = llm_service.complete_json(
        "fault_analysis",
        FaultAnalysisResult,
        tier="smart",
        learner_message=content,
        recent_context=context,
        categories=", ".join(ERROR_CATEGORY_VALUES),
    )
    return _persist_faults(session, message_id, content, user_id, parsed.errors)


def analyze_message_in_background(
    message_id: int,
    user_id: int = DEFAULT_USER_ID,
    llm_service: LLMService | None = None,
) -> None:
    """Run silent fault analysis with a dedicated database session after response return."""
    if llm_service is None:
        return
    try:
        with database.SessionLocal() as fresh_session:
            analyze_user_message(fresh_session, message_id, user_id, llm_service)
    except ExternalServiceError as error:
        logger.warning(
            "Silent fault analysis skipped for message %s: %s",
            message_id,
            error.message,
        )
    except Exception:
        logger.exception("Unexpected error during silent fault analysis for message %s", message_id)
