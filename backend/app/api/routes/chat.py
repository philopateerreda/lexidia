"""Local-user chat session, detail, and synchronous message routes."""

from fastapi import APIRouter, BackgroundTasks, Request
from fastapi import status as http_status

from backend.app.core.deps import CurrentUserDep, SessionDep
from backend.app.schemas.chat import (
    ChatMessageCreate,
    ChatMessageExchange,
    ChatSessionCharacterUpdate,
    ChatSessionCreate,
    ChatSessionDetail,
    ChatSessionListResponse,
    ChatSessionSummary,
    SuggestionResponse,
)
from backend.app.services.chat.service import (
    create_chat_session,
    get_chat_session,
    list_chat_sessions,
    send_chat_message,
    set_chat_character,
)
from backend.app.services.chat.suggestions import get_chat_suggestions
from backend.app.services.faults.analyzer import analyze_message_in_background

router = APIRouter(prefix="/api/chat/sessions", tags=["chat"])


@router.post("", response_model=ChatSessionDetail, status_code=http_status.HTTP_201_CREATED)
def create(
    session: SessionDep, user: CurrentUserDep, payload: ChatSessionCreate
) -> ChatSessionDetail:
    """Create an empty free-chat session owned by local user ID 1."""
    return create_chat_session(session, payload, user.id)


@router.get("", response_model=ChatSessionListResponse)
def index(session: SessionDep, user: CurrentUserDep) -> ChatSessionListResponse:
    """List owned conversations newest-first."""
    return list_chat_sessions(session, user.id)


@router.get("/{session_id}", response_model=ChatSessionDetail)
def detail(session: SessionDep, user: CurrentUserDep, session_id: int) -> ChatSessionDetail:
    """Return one owned conversation and its chronological messages."""
    return get_chat_session(session, session_id, user.id)


@router.post("/{session_id}/messages", response_model=ChatMessageExchange)
def message(
    session: SessionDep,
    user: CurrentUserDep,
    request: Request,
    background_tasks: BackgroundTasks,
    session_id: int,
    payload: ChatMessageCreate,
) -> ChatMessageExchange:
    """Generate and atomically persist a user/assistant exchange."""
    exchange = send_chat_message(
        session, session_id, payload.content, request.app.state.llm_service, user.id
    )
    background_tasks.add_task(
        analyze_message_in_background,
        exchange.user_message.id,
        user.id,
        request.app.state.llm_service,
    )
    return exchange


@router.get("/{session_id}/suggestions", response_model=SuggestionResponse)
def suggestions(
    session: SessionDep, user: CurrentUserDep, request: Request, session_id: int
) -> SuggestionResponse:
    """Return 3-5 candidate vocabulary suggestions for the next reply."""
    return get_chat_suggestions(session, session_id, request.app.state.llm_service, user.id)


@router.put("/{session_id}/character", response_model=ChatSessionSummary)
def change_character(
    session: SessionDep,
    user: CurrentUserDep,
    session_id: int,
    payload: ChatSessionCharacterUpdate,
) -> ChatSessionSummary:
    """Attach or clear a character persona on an owned conversation."""
    return set_chat_character(session, session_id, payload.character_id, user.id)
