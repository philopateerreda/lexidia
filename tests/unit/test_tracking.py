"""Unit tests for target pinning, meta-question guard, and implicit chat reviews."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.database import write_transaction
from backend.app.core.errors import ConflictError
from backend.app.models.word import ReviewLog, UserWord
from backend.app.services.flashcards.scheduler import new_card
from backend.app.services.vocab.tracking import (
    apply_chat_usage_tracking,
    is_meta_question,
    set_word_target,
)


def test_meta_question_guard_filters_short_and_definitional_messages() -> None:
    """Short prompts and definitional questions never award chat mastery credit."""
    assert is_meta_question("resilient") is True
    assert is_meta_question("Use resilient today") is True
    assert is_meta_question("What does resilient mean in English?") is True
    assert is_meta_question("Can you tell me the meaning of take off?") is True
    assert is_meta_question("How do you use epistemic in a formal essay?") is True
    assert is_meta_question("Define resilient for me please") is True
    assert is_meta_question("She stayed resilient while building new habits every day.") is False


def test_target_pin_cap_and_learning_restriction(db_session: Session) -> None:
    """Only learning words can be pinned and the configured target limit is enforced."""
    card = new_card()
    with write_transaction(db_session):
        first = UserWord(
            user_id=1,
            lemma="resilient",
            status="learning",
            fsrs_card=card.card_json,
            due=card.due,
            state=card.state,
        )
        second = UserWord(
            user_id=1,
            lemma="curious",
            status="learning",
            fsrs_card=card.card_json,
            due=card.due,
            state=card.state,
        )
        known = UserWord(user_id=1, lemma="apple", status="known")
        db_session.add_all([first, second, known])

    with pytest.raises(ConflictError, match="Only learning"):
        set_word_target(db_session, known.id, True, target_limit=1)

    pinned = set_word_target(db_session, first.id, True, target_limit=1)
    assert pinned.is_target is True
    with pytest.raises(ConflictError, match="at most 1"):
        set_word_target(db_session, second.id, True, target_limit=1)

    unpinned = set_word_target(db_session, first.id, False, target_limit=1)
    assert unpinned.is_target is False
    now_pinned = set_word_target(db_session, second.id, True, target_limit=1)
    assert now_pinned.is_target is True


def test_implicit_review_updates_mastery_and_obeys_cooldown(db_session: Session) -> None:
    """Genuine usage updates mastery and runs one FSRS Good review per cooldown window."""
    t0 = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)
    card = new_card(t0)
    with write_transaction(db_session):
        word = UserWord(
            user_id=1,
            lemma="take off",
            status="learning",
            fsrs_card=card.card_json,
            due=card.due,
            state=card.state,
        )
        db_session.add(word)

    with write_transaction(db_session):
        used_meta = apply_chat_usage_tracking(
            db_session, 1, "What does take off mean?", t0, 0.25, 12
        )
    assert used_meta == []

    with write_transaction(db_session):
        used_1 = apply_chat_usage_tracking(
            db_session, 1, "Our flight took off right on schedule today.", t0, 0.25, 12
        )
    assert used_1 == ["take off"]
    db_session.refresh(word)
    assert word.mastery_weight == pytest.approx(0.25)
    assert word.last_used_at == t0
    logs = list(db_session.scalars(select(ReviewLog).where(ReviewLog.user_word_id == word.id)))
    assert len(logs) == 1
    assert logs[0].kind == "implicit_chat" and logs[0].rating == 3

    t_within = t0 + timedelta(hours=4)
    with write_transaction(db_session):
        used_2 = apply_chat_usage_tracking(
            db_session, 1, "Her new small business really took off last autumn.", t_within, 0.25, 12
        )
    assert used_2 == ["take off"]
    db_session.refresh(word)
    assert word.mastery_weight == pytest.approx(0.4375)
    logs_after_cooldown_block = list(
        db_session.scalars(select(ReviewLog).where(ReviewLog.user_word_id == word.id))
    )
    assert len(logs_after_cooldown_block) == 1

    t_after = t0 + timedelta(hours=13)
    with write_transaction(db_session):
        used_3 = apply_chat_usage_tracking(
            db_session, 1, "The plane will take off again at noon.", t_after, 0.25, 12
        )
    assert used_3 == ["take off"]
    logs_after_cooldown = list(
        db_session.scalars(select(ReviewLog).where(ReviewLog.user_word_id == word.id))
    )
    assert len(logs_after_cooldown) == 2
