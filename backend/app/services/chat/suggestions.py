"""Deterministic candidate pool and fast-tier chat word suggestions with fallback."""

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.constants import DEFAULT_USER_ID
from backend.app.core.errors import ExternalServiceError, NotFoundError
from backend.app.llm.service import LLMService
from backend.app.models.chat import ChatSession
from backend.app.models.word import UserWord
from backend.app.schemas.chat import SuggestionItem, SuggestionResponse

_POOL_LIMIT = 10
_SUGGESTION_LIMIT = 5


class _LLMSuggestion(BaseModel):
    lemma: str
    hint: str


class _SuggestionsPayload(BaseModel):
    suggestions: list[_LLMSuggestion] = Field(default_factory=list)


def _recently_used_lemmas(chat_session: ChatSession, recent_messages: int = 6) -> set[str]:
    user_messages = [item for item in chat_session.messages if item.role == "user"][
        -recent_messages:
    ]
    used: set[str] = set()
    for message in user_messages:
        targets = (message.meta or {}).get("used_targets", [])
        if isinstance(targets, list):
            used.update(str(item).strip().lower() for item in targets if str(item).strip())
    return used


def select_suggestion_pool(
    session: Session,
    chat_session: ChatSession,
    user_id: int = DEFAULT_USER_ID,
    limit: int = _POOL_LIMIT,
) -> list[UserWord]:
    """Select up to ten learning candidates: pinned targets first, then low mastery/soon due."""
    recently_used = _recently_used_lemmas(chat_session)
    filters = [UserWord.user_id == user_id, UserWord.status == "learning"]
    if recently_used:
        filters.append(UserWord.lemma.notin_(recently_used))
    statement = (
        select(UserWord)
        .where(*filters)
        .order_by(
            UserWord.is_target.desc(),
            UserWord.mastery_weight.asc(),
            UserWord.due.is_(None),
            UserWord.due.asc(),
            UserWord.id.asc(),
        )
        .limit(limit)
    )
    return list(session.scalars(statement))


def _recent_excerpt(chat_session: ChatSession, count: int = 4) -> str:
    tail = chat_session.messages[-count:]
    if not tail:
        return "New conversation; suggest useful starter vocabulary."
    return "\n".join(f"{item.role}: {item.content[:240]}" for item in tail)


def _fallback_hint(word: UserWord) -> str:
    entry = word.dictionary_entry
    if entry and entry.definition:
        snippet = entry.definition.strip().rstrip(".")
        return f"Meaning: {snippet[:72]}."
    return "Try weaving this word naturally into your reply."


def _to_item(word: UserWord, hint: str) -> SuggestionItem:
    entry = word.dictionary_entry
    return SuggestionItem(
        word_id=word.id,
        lemma=word.lemma,
        pos=word.pos or (entry.pos if entry else None),
        cefr_level=entry.cefr_level if entry else None,
        is_target=word.is_target,
        mastery_weight=word.mastery_weight,
        hint=hint.strip() or _fallback_hint(word),
    )


def _fallback_items(pool: list[UserWord]) -> list[SuggestionItem]:
    return [_to_item(word, _fallback_hint(word)) for word in pool[:_SUGGESTION_LIMIT]]


def _map_llm_suggestions(
    suggestions: list[_LLMSuggestion], by_lemma: dict[str, UserWord]
) -> list[SuggestionItem]:
    items: list[SuggestionItem] = []
    seen: set[str] = set()
    for suggested in suggestions:
        lemma = suggested.lemma.strip().lower()
        if lemma in by_lemma and lemma not in seen:
            seen.add(lemma)
            items.append(_to_item(by_lemma[lemma], suggested.hint))
        if len(items) >= _SUGGESTION_LIMIT:
            break
    return items


def get_chat_suggestions(
    session: Session,
    session_id: int,
    llm_service: LLMService,
    user_id: int = DEFAULT_USER_ID,
) -> SuggestionResponse:
    """Suggest 3-5 candidate deck words for the active chat, falling back cleanly."""
    chat_session = session.scalar(
        select(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == user_id)
    )
    if chat_session is None:
        raise NotFoundError("The chat session does not exist.")
    pool = select_suggestion_pool(session, chat_session, user_id)
    if not pool:
        return SuggestionResponse(session_id=session_id, source="empty", items=[])
    by_lemma = {word.lemma: word for word in pool}
    candidates = [
        {
            "lemma": word.lemma,
            "pos": word.pos or (word.dictionary_entry.pos if word.dictionary_entry else None),
            "definition": (
                word.dictionary_entry.definition[:100] if word.dictionary_entry else None
            ),
            "is_target": word.is_target,
        }
        for word in pool
    ]
    try:
        result = llm_service.complete_json(
            "suggest_words",
            _SuggestionsPayload,
            tier="fast",
            candidates=candidates,
            recent_context=_recent_excerpt(chat_session),
        )
    except ExternalServiceError:
        return SuggestionResponse(
            session_id=session_id, source="fallback", items=_fallback_items(pool)
        )
    items = _map_llm_suggestions(result.suggestions, by_lemma)
    if not items:
        return SuggestionResponse(
            session_id=session_id, source="fallback", items=_fallback_items(pool)
        )
    return SuggestionResponse(session_id=session_id, source="llm", items=items)
