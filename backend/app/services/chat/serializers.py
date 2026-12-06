"""Convert chat ORM aggregates into stable public response schemas."""

from backend.app.models.chat import ChatMessage, ChatSession
from backend.app.schemas.chat import ChatMessageResponse, ChatSessionSummary


def message_response(message: ChatMessage) -> ChatMessageResponse:
    """Serialize one persisted message without exposing internal session state."""
    return ChatMessageResponse(
        id=message.id,
        session_id=message.session_id,
        role=message.role,
        content=message.content,
        meta=message.meta or {},
        created_at=message.created_at,
    )


def session_summary(chat_session: ChatSession) -> ChatSessionSummary:
    """Serialize list/detail metadata with an accurate loaded message count."""
    return ChatSessionSummary(
        id=chat_session.id,
        title=chat_session.title,
        mode=chat_session.mode,
        created_at=chat_session.created_at,
        message_count=len(chat_session.messages),
    )
