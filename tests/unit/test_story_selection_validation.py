"""Deck prioritization and real-spaCy story target-validation unit tests."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from backend.app.core.database import write_transaction
from backend.app.core.errors import ValidationFailed
from backend.app.models.word import UserWord
from backend.app.services.story.selection import select_story_words
from backend.app.services.story.validation import validate_story_targets


def test_story_selection_prioritizes_due_then_low_mastery(db_session: Session) -> None:
    """Automatic selection includes only learning rows with deterministic due/mastery ordering."""
    now = datetime.now(UTC)
    words = [
        UserWord(
            id=1,
            user_id=1,
            lemma="later",
            status="learning",
            mastery_weight=0.1,
            due=now + timedelta(days=1),
        ),
        UserWord(
            id=2,
            user_id=1,
            lemma="overdue",
            status="learning",
            mastery_weight=0.9,
            due=now - timedelta(days=2),
        ),
        UserWord(
            id=3,
            user_id=1,
            lemma="earlyweak",
            status="learning",
            mastery_weight=0.1,
            due=now - timedelta(days=1),
        ),
        UserWord(id=4, user_id=1, lemma="known", status="known", mastery_weight=0.0, due=None),
    ]
    with write_transaction(db_session):
        db_session.add_all(words)
    selected = select_story_words(db_session, 1, 3, None)
    assert [word.id for word in selected] == [2, 3, 1]
    explicit = select_story_words(db_session, 1, 1, [3, 2, 3])
    assert [word.id for word in explicit] == [3, 2]
    with pytest.raises(ValidationFailed):
        select_story_words(db_session, 1, 1, [4])
    with pytest.raises(ValidationFailed):
        select_story_words(db_session, 1, 1, [999])


def test_story_selection_empty_deck_is_a_clean_validation_error(db_session: Session) -> None:
    """No eligible learning words produce a domain error rather than an empty-target story."""
    with pytest.raises(ValidationFailed, match="at least one"):
        select_story_words(db_session, 1, 8, None)


def test_story_validation_uses_lemmas_phrases_and_not_substrings() -> None:
    """Inflected single words and phrasal verbs match while substrings/absent words do not."""
    found, missing = validate_story_targets(
        "The cats took off before sunrise. A butterfly followed.",
        ["cat", "take off", "dog", "catapult", "butterfly"],
    )
    assert found == ["cat", "take off", "butterfly"]
    assert missing == ["dog", "catapult"]
