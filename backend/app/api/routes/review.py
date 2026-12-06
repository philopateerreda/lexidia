"""Due review queue, rating, and deck statistics routes."""

from fastapi import APIRouter, Request

from backend.app.core.deps import CurrentUserDep, SessionDep
from backend.app.schemas.dictionary import (
    ReviewQueueResponse,
    ReviewRequest,
    ReviewResponse,
    ReviewStats,
)
from backend.app.services.flashcards.deck import get_due_queue, get_review_stats, review_word

router = APIRouter(prefix="/api/review", tags=["review"])


@router.get("/due", response_model=ReviewQueueResponse)
def due(session: SessionDep, user: CurrentUserDep, request: Request) -> ReviewQueueResponse:
    """Return due learning cards with real per-rating FSRS interval previews."""
    return get_due_queue(session, user.id, request.app.state.settings.DAILY_NEW_CARD_LIMIT)


@router.get("/stats", response_model=ReviewStats)
def stats(session: SessionDep, user: CurrentUserDep, request: Request) -> ReviewStats:
    """Return deck counts and the daily new-card allowance."""
    return get_review_stats(session, user.id, request.app.state.settings.DAILY_NEW_CARD_LIMIT)


@router.post("/{word_id}", response_model=ReviewResponse)
def review(
    session: SessionDep,
    user: CurrentUserDep,
    request: Request,
    word_id: int,
    payload: ReviewRequest,
) -> ReviewResponse:
    """Apply and persist one Again, Hard, Good, or Easy FSRS rating."""
    return review_word(
        session,
        word_id,
        payload.rating,
        user.id,
        request.app.state.settings.DAILY_NEW_CARD_LIMIT,
    )
