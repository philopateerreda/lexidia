"""Daily new-card throttling and due eligibility service tests."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from backend.app.core.errors import ConflictError
from backend.app.models.word import UserWord
from backend.app.schemas.dictionary import WordAddRequest
from backend.app.services.flashcards.deck import add_word, get_due_queue, review_word

NOW = datetime.now(UTC).replace(microsecond=0) + timedelta(minutes=1)


def test_daily_limit_throttles_new_cards_but_not_learning_reviews(db_session: Session) -> None:
    """Only the configured number of unseen cards enters queue or accepts review."""
    first = add_word(db_session, WordAddRequest(lemma="run")).word
    second = add_word(db_session, WordAddRequest(lemma="bright")).word
    first_row = db_session.get(UserWord, first.id)
    assert first_row is not None
    first_row.created_at = NOW - timedelta(days=1)
    db_session.commit()
    queue = get_due_queue(db_session, daily_new_limit=1, now=NOW)
    assert queue.total_available == 1
    assert queue.stats.new_remaining == 1
    review_word(db_session, first.id, 3, daily_new_limit=1, now=NOW)
    blocked = get_due_queue(db_session, daily_new_limit=1, now=NOW + timedelta(seconds=1))
    assert blocked.total_available == 0
    assert blocked.stats.new_remaining == 0
    assert blocked.stats.due == 1
    with pytest.raises(ConflictError, match="daily new-card limit"):
        review_word(db_session, second.id, 3, daily_new_limit=1, now=NOW + timedelta(seconds=1))


def test_nonlearning_and_future_cards_never_enter_due_queue(db_session: Session) -> None:
    """Known/ignored status and future FSRS due dates are excluded from review."""
    word = add_word(db_session, WordAddRequest(lemma="run")).word
    future = review_word(db_session, word.id, 4, now=NOW).word
    assert future.due == NOW + timedelta(days=8)
    assert get_due_queue(db_session, now=NOW + timedelta(days=1)).total_available == 0
    from backend.app.services.words.service import ignore_word

    ignore_word(db_session, word.id)
    assert get_due_queue(db_session, now=NOW + timedelta(days=9)).total_available == 0
