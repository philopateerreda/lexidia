"""Searchable vocabulary listing and learner status lifecycle operations."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.constants import DEFAULT_USER_ID
from backend.app.core.database import write_transaction
from backend.app.core.errors import NotFoundError
from backend.app.models.word import UserWord
from backend.app.schemas.dictionary import WordListResponse, WordResponse
from backend.app.services.flashcards.scheduler import load_card, new_card
from backend.app.services.words.serializers import word_response


def list_words(
    session: Session,
    user_id: int = DEFAULT_USER_ID,
    query: str = "",
    status: str | None = None,
    page: int = 1,
    page_size: int = 25,
    is_target: bool | None = None,
) -> WordListResponse:
    """Return a filtered, stable page ordered by due date and lemma."""
    filters = [UserWord.user_id == user_id]
    if query.strip():
        filters.append(UserWord.lemma.contains(query.strip().lower()))
    if status:
        filters.append(UserWord.status == status)
    if is_target is not None:
        filters.append(UserWord.is_target.is_(is_target))
    total = int(session.scalar(select(func.count()).select_from(UserWord).where(*filters)) or 0)
    statement = (
        select(UserWord)
        .where(*filters)
        .order_by(UserWord.due.is_(None), UserWord.due, UserWord.lemma)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [word_response(word) for word in session.scalars(statement)]
    return WordListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size,
    )


def _owned_word(session: Session, word_id: int, user_id: int) -> UserWord:
    word = session.scalar(
        select(UserWord).where(UserWord.id == word_id, UserWord.user_id == user_id)
    )
    if word is None:
        raise NotFoundError("The learner word does not exist.")
    return word


def set_word_status(
    session: Session, word_id: int, status: str, user_id: int = DEFAULT_USER_ID
) -> WordResponse:
    """Move a word among learning, known, and ignored without duplicating it."""
    with write_transaction(session):
        word = _owned_word(session, word_id, user_id)
        word.status = status
        if status == "learning":
            if not word.fsrs_card:
                card = new_card()
                word.fsrs_card = card.card_json
                word.due = card.due
                word.state = card.state
                word.last_review = None
            elif word.due is None:
                word.due = load_card(word.fsrs_card).due
        else:
            word.due = None
            word.is_target = False
        session.flush()
        response = word_response(word)
    return response


def ignore_word(session: Session, word_id: int, user_id: int = DEFAULT_USER_ID) -> WordResponse:
    """Ignore a word and remove it from review due filtering."""
    return set_word_status(session, word_id, "ignored", user_id)


def remove_word(session: Session, word_id: int, user_id: int = DEFAULT_USER_ID) -> None:
    """Permanently remove a spine row and its cascaded review history."""
    with write_transaction(session):
        word = _owned_word(session, word_id, user_id)
        session.delete(word)
