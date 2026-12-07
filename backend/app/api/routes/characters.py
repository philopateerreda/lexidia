"""Built-in character listing and custom persona CRUD routes."""

from fastapi import APIRouter, Request, Response
from fastapi import status as http_status

from backend.app.core.deps import CurrentUserDep, SessionDep
from backend.app.schemas.character import (
    CharacterCreateRequest,
    CharacterListResponse,
    CharacterResponse,
    CharacterUpdateRequest,
)
from backend.app.services.characters.service import (
    create_character,
    delete_character,
    list_characters,
    update_character,
)

router = APIRouter(prefix="/api/characters", tags=["characters"])


@router.get("", response_model=CharacterListResponse)
def index(session: SessionDep, user: CurrentUserDep, request: Request) -> CharacterListResponse:
    """List seeded built-in characters and custom learner characters."""
    return list_characters(session, request.app.state.settings.DATA_DIR, user.id)


@router.post("", response_model=CharacterResponse, status_code=http_status.HTTP_201_CREATED)
def create(
    session: SessionDep, user: CurrentUserDep, payload: CharacterCreateRequest
) -> CharacterResponse:
    """Create a custom AI chat character validated by CharacterProfile."""
    return create_character(session, payload, user.id)


@router.put("/{character_id}", response_model=CharacterResponse)
def update(
    session: SessionDep,
    user: CurrentUserDep,
    character_id: int,
    payload: CharacterUpdateRequest,
) -> CharacterResponse:
    """Update a custom character while protecting built-in presets."""
    return update_character(session, character_id, payload, user.id)


@router.delete("/{character_id}", status_code=http_status.HTTP_204_NO_CONTENT)
def remove(session: SessionDep, user: CurrentUserDep, character_id: int) -> Response:
    """Delete a custom character; built-in characters return 409 Conflict."""
    delete_character(session, character_id, user.id)
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)
