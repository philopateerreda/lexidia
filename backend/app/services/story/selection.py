"""Select owned learning words explicitly or by due/mastery priority."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.errors import ValidationFailed
from backend.app.models.word import UserWord


def select_story_words(
    session: Session, user_id: int, word_count: int, word_ids: Sequence[int] | None
) -> list[UserWord]:
    """Return explicit learning words or automatic due/low-mastery candidates."""
    if word_ids:
        ordered_ids = list(dict.fromkeys(word_ids))
        words = list(
            session.scalars(
                select(UserWord).where(
                    UserWord.user_id == user_id,
                    UserWord.status == "learning",
                    UserWord.id.in_(ordered_ids),
                )
            )
        )
        by_id = {word.id: word for word in words}
        if len(by_id) != len(ordered_ids):
            raise ValidationFailed(
                "Every selected story word must be a learning word in your deck."
            )
        return [by_id[item] for item in ordered_ids]
    words = list(
        session.scalars(
            select(UserWord)
            .where(UserWord.user_id == user_id, UserWord.status == "learning")
            .order_by(
                UserWord.due.is_(None),
                UserWord.due,
                UserWord.mastery_weight,
                UserWord.id,
            )
            .limit(word_count)
        )
    )
    if not words:
        raise ValidationFailed("Add at least one learning word before generating a story.")
    return words
