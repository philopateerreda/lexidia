"""Create, list, inspect, and atomically extend local-user chat sessions."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.constants import DEFAULT_USER_ID
from backend.app.core.database import write_transaction
from backend.app.core.errors import NotFoundError, ValidationFailed
from backend.app.llm.service import LLMService
from backend.app.models.chat import ChatMessage, ChatSession
from backend.app.models.user import utc_now
from backend.app.schemas.chat import (
    ChatMessageExchange,
    ChatSessionCreate,
    ChatSessionDetail,
    ChatSessionListResponse,
)
from backend.app.services.chat.prompt_builder import build_chat_messages
from backend.app.services.chat.serializers import message_response, session_summary
from backend.app.services.vocab.tracking import apply_chat_usage_tracking


def _owned_session(session: Session, session_id: int, user_id: int) -> ChatSession:
    chat_session = session.scalar(
        select(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == user_id)
    )
    if chat_session is None:
        raise NotFoundError("The chat session does not exist.")
    return chat_session


def create_chat_session(
    session: Session, payload: ChatSessionCreate, user_id: int = DEFAULT_USER_ID
) -> ChatSessionDetail:
    """Create one empty free-chat session for the default local learner."""
    title = (payload.title or "").strip() or "New conversation"
    with write_transaction(session):
        chat_session = ChatSession(user_id=user_id, title=title, mode=payload.mode)
        session.add(chat_session)
        session.flush()
        response = ChatSessionDetail(**session_summary(chat_session).model_dump(), messages=[])
    return response


def list_chat_sessions(session: Session, user_id: int = DEFAULT_USER_ID) -> ChatSessionListResponse:
    """List owned chat conversations newest-first with accurate message counts."""
    chat_sessions = session.scalars(
        select(ChatSession)
        .where(ChatSession.user_id == user_id, ChatSession.mode != "calibration")
        .order_by(ChatSession.created_at.desc(), ChatSession.id.desc())
    )
    return ChatSessionListResponse(items=[session_summary(item) for item in chat_sessions])


def get_chat_session(
    session: Session, session_id: int, user_id: int = DEFAULT_USER_ID
) -> ChatSessionDetail:
    """Return an owned session and its chronological persisted messages."""
    chat_session = _owned_session(session, session_id, user_id)
    return ChatSessionDetail(
        **session_summary(chat_session).model_dump(),
        messages=[message_response(item) for item in chat_session.messages],
    )


def _validated_content(content: str) -> str:
    cleaned = content.strip()
    if not cleaned:
        raise ValidationFailed("A chat message must contain visible text.")
    return cleaned


def _persist_exchange(
    session: Session,
    session_id: int,
    user_id: int,
    cleaned: str,
    reply: str,
    first_message: bool,
    llm_service: LLMService,
) -> ChatMessageExchange:
    moment = utc_now()
    with write_transaction(session):
        chat_session = _owned_session(session, session_id, user_id)
        if first_message and chat_session.title == "New conversation":
            chat_session.title = cleaned[:80]
        used_targets = apply_chat_usage_tracking(
            session,
            user_id,
            cleaned,
            moment,
            llm_service.settings.MASTERY_GAIN,
            llm_service.settings.IMPLICIT_REVIEW_COOLDOWN_HOURS,
        )
        user_message = ChatMessage(
            session=chat_session,
            role="user",
            content=cleaned,
            meta={"used_targets": used_targets} if used_targets else {},
            created_at=moment,
        )
        assistant_message = ChatMessage(
            session=chat_session,
            role="assistant",
            content=reply,
            meta={
                "task": "chat_reply",
                "tier": "fast",
                "provider": llm_service.provider_name,
                "model": llm_service.model_for("fast"),
            },
            created_at=moment,
        )
        session.add_all([user_message, assistant_message])
        session.flush()
        return ChatMessageExchange(
            session=session_summary(chat_session),
            user_message=message_response(user_message),
            assistant_message=message_response(assistant_message),
        )


def send_chat_message(
    session: Session,
    session_id: int,
    content: str,
    llm_service: LLMService,
    user_id: int = DEFAULT_USER_ID,
) -> ChatMessageExchange:
    """Generate one reply, then persist user and assistant messages atomically."""
    cleaned = _validated_content(content)
    chat_session = _owned_session(session, session_id, user_id)
    history = list(chat_session.messages)
    messages = build_chat_messages(history, cleaned, llm_service.renderer)
    reply = llm_service.complete_text("chat_reply", messages=messages)
    session.rollback()
    return _persist_exchange(session, session_id, user_id, cleaned, reply, not history, llm_service)
