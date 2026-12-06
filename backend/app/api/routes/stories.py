"""Synchronous marked-story generation from local learning-deck words."""

from fastapi import APIRouter, Request

from backend.app.core.deps import CurrentUserDep, SessionDep
from backend.app.schemas.story import StoryRequest, StoryResponse
from backend.app.services.story.service import generate_story

router = APIRouter(prefix="/api/stories", tags=["stories"])


@router.post("", response_model=StoryResponse)
def create(
    session: SessionDep, user: CurrentUserDep, request: Request, payload: StoryRequest
) -> StoryResponse:
    """Generate and NLP-validate one story using selected or prioritized deck words."""
    return generate_story(session, payload, request.app.state.llm_service, user.id)
