"""Learner vocabulary add, list, status, ignore, and removal routes."""

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request, Response
from fastapi import status as http_status

from backend.app.core.constants import DEFAULT_WORDS_PAGE_SIZE, MAX_WORDS_PAGE_SIZE
from backend.app.core.deps import CurrentUserDep, SessionDep
from backend.app.schemas.dictionary import (
    WordAddRequest,
    WordAddResponse,
    WordListResponse,
    WordResponse,
    WordStatusRequest,
    WordTargetRequest,
)
from backend.app.schemas.insights import (
    WordContrastRequest,
    WordContrastResponse,
    WordSceneResponse,
)
from backend.app.services.flashcards.deck import add_word
from backend.app.services.vocab.insights import contrast_word, mental_scene
from backend.app.services.vocab.tracking import set_word_target
from backend.app.services.words.service import ignore_word, list_words, remove_word, set_word_status

router = APIRouter(prefix="/api/words", tags=["words"])


@router.get("", response_model=WordListResponse)
def index(
    session: SessionDep,
    user: CurrentUserDep,
    q: Annotated[str, Query(max_length=100)] = "",
    status: Literal["learning", "known", "ignored"] | None = None,
    is_target: bool | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=MAX_WORDS_PAGE_SIZE)] = DEFAULT_WORDS_PAGE_SIZE,
) -> WordListResponse:
    """List searchable learner words with due/source/status metadata."""
    return list_words(session, user.id, q, status, page, page_size, is_target)


@router.post("", response_model=WordAddResponse, status_code=http_status.HTTP_201_CREATED)
def create(session: SessionDep, user: CurrentUserDep, payload: WordAddRequest) -> WordAddResponse:
    """Idempotently save one captured word and initialize its FSRS card."""
    return add_word(session, payload, user.id)


@router.put("/{word_id}/status", response_model=WordResponse)
def change_status(
    session: SessionDep, user: CurrentUserDep, word_id: int, payload: WordStatusRequest
) -> WordResponse:
    """Set learning, known, or ignored status for an owned word."""
    return set_word_status(session, word_id, payload.status, user.id)


@router.put("/{word_id}/target", response_model=WordResponse)
def toggle_target(
    session: SessionDep,
    user: CurrentUserDep,
    request: Request,
    word_id: int,
    payload: WordTargetRequest,
) -> WordResponse:
    """Pin or unpin a learning word as an active chat target."""
    return set_word_target(
        session,
        word_id,
        payload.is_target,
        request.app.state.settings.TARGET_WORD_LIMIT,
        user.id,
    )


@router.post("/{word_id}/ignore", response_model=WordResponse)
def ignore(session: SessionDep, user: CurrentUserDep, word_id: int) -> WordResponse:
    """Ignore an owned word so it no longer enters reviews."""
    return ignore_word(session, word_id, user.id)


@router.delete("/{word_id}", status_code=http_status.HTTP_204_NO_CONTENT)
def remove(session: SessionDep, user: CurrentUserDep, word_id: int) -> Response:
    """Permanently remove an owned word and its review logs."""
    remove_word(session, word_id, user.id)
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)


@router.post("/{lemma}/contrast", response_model=WordContrastResponse)
def contrast(
    session: SessionDep,
    user: CurrentUserDep,
    request: Request,
    lemma: str,
    payload: WordContrastRequest | None = None,
) -> WordContrastResponse:
    """Contrast one word or phrase against WordNet synonyms or a custom word."""
    _ = user.id
    compare_with = payload.compare_with if payload else None
    return contrast_word(
        session,
        lemma,
        compare_with,
        request.app.state.llm_service,
        request.app.state.settings.DATA_DIR,
    )


@router.post("/{lemma}/scene", response_model=WordSceneResponse)
def scene(
    session: SessionDep,
    user: CurrentUserDep,
    request: Request,
    lemma: str,
) -> WordSceneResponse:
    """Generate a memorable sensory mental scene for one word or phrase."""
    _ = user.id
    return mental_scene(session, lemma, request.app.state.llm_service)
