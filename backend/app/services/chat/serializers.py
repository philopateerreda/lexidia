"""Convert chat ORM aggregates into stable public response schemas."""

from backend.app.models.chat import ChatMessage, ChatSession
from backend.app.schemas.chat import ChatMessageResponse, ChatSessionSummary


def message_response(message: ChatMessage) -> ChatMessageResponse:
    """Serialize one persisted message without exposing internal session state."""
    return ChatMessageResponse(
        id=message.id,
        session_id=message.session_id,
        role=message.role,  # type: ignore[arg-type]
        content=message.content,
        meta=message.meta or {},
        created_at=message.created_at,
    )


def session_summary(chat_session: ChatSession) -> ChatSessionSummary:
    """Serialize list/detail metadata including character TTS settings and media link."""
    character = chat_session.character
    profile = character.profile if character else {}
    media = chat_session.media_source
    return ChatSessionSummary(
        id=chat_session.id,
        title=chat_session.title,
        mode=chat_session.mode,
        character_id=chat_session.character_id,
        character_name=character.name if character else None,
        character_voice_uri=profile.get("voice_uri") if character else None,
        character_voice_lang=profile.get("voice_lang") if character else None,
        character_voice_rate=profile.get("voice_rate") if character else None,
        media_source_id=chat_session.media_source_id,
        media_title=media.title if media else None,
        created_at=chat_session.created_at,
        message_count=len(chat_session.messages),
    )
