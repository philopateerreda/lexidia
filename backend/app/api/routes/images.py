"""Cached vocabulary illustration listing, generation, selection, and serving routes."""

from fastapi import APIRouter, Request, Response

from backend.app.core.deps import CurrentUserDep, SessionDep
from backend.app.schemas.images import (
    WordImageGenerateRequest,
    WordImageGenerateResponse,
    WordImagesResponse,
)
from backend.app.services.images.providers import create_image_provider
from backend.app.services.images.service import (
    generate_word_image,
    get_word_images,
    read_cached_image,
    select_word_image,
)

router = APIRouter(tags=["images"])


@router.get("/api/words/{lemma}/images", response_model=WordImagesResponse)
def list_images(
    session: SessionDep,
    user: CurrentUserDep,
    request: Request,
    lemma: str,
) -> WordImagesResponse:
    """Return cached illustrations, default prompt, provider mode, and selection."""
    return get_word_images(session, request.app.state.settings, lemma, user.id)


@router.post("/api/words/{lemma}/images", response_model=WordImageGenerateResponse)
def generate(
    session: SessionDep,
    user: CurrentUserDep,
    request: Request,
    lemma: str,
    payload: WordImageGenerateRequest | None = None,
) -> WordImageGenerateResponse:
    """Generate or reuse one cached vocabulary illustration from an editable prompt."""
    settings = request.app.state.settings
    provider = getattr(request.app.state, "image_provider", None) or create_image_provider(settings)
    prompt = payload.prompt if payload else None
    return generate_word_image(session, settings, provider, lemma, prompt, user.id)


@router.put("/api/words/{lemma}/images/{image_id}/select", response_model=WordImagesResponse)
def choose(
    session: SessionDep,
    user: CurrentUserDep,
    request: Request,
    lemma: str,
    image_id: int,
) -> WordImagesResponse:
    """Select one cached illustration as the learner's active deck image."""
    return select_word_image(session, request.app.state.settings, lemma, image_id, user.id)


@router.get("/api/images/{image_id}/file")
def serve_file(session: SessionDep, request: Request, image_id: int) -> Response:
    """Serve raw cached image bytes with an explicit media content type."""
    content, content_type = read_cached_image(session, request.app.state.settings, image_id)
    return Response(content=content, media_type=content_type)
