"""Target-word pinning, meta-question guard, and implicit chat mastery tracking."""

import re
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.constants import DEFAULT_USER_ID, META_MIN_MESSAGE_WORDS
from backend.app.core.database import write_transaction
from backend.app.core.errors import ConflictError, NotFoundError
from backend.app.models.word import ReviewLog, UserWord
from backend.app.nlp.analyzer import match_targets
from backend.app.schemas.dictionary import WordResponse
from backend.app.services.flashcards.scheduler import new_card, review_serialized_card
from backend.app.services.words.serializers import word_response

_META_PATTERNS = (
    re.compile(r"\bwhat\s+(?:does|do)\b.+\bmean\b", re.IGNORECASE),
    re.compile(r"\b(?:what\s+is\s+the\s+)?meaning\s+of\b", re.IGNORECASE),
    re.compile(r"\bhow\s+(?:do\s+you|to|should\s+i)\s+use\b", re.IGNORECASE),
    re.compile(r"\b(?:define|definition\s+of)\b", re.IGNORECASE),
    re.compile(r"\bexplain\s+(?:what|the\s+word)\b", re.IGNORECASE),
)
_WORD_TOKEN_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")


def set_word_target(
    session: Session,
    word_id: int,
    is_target: bool,
    target_limit: int,
    user_id: int = DEFAULT_USER_ID,
) -> WordResponse:
    """Toggle target pinning on an owned learning word while enforcing the cap."""
    with write_transaction(session):
        word = session.scalar(
            select(UserWord).where(UserWord.id == word_id, UserWord.user_id == user_id)
        )
        if word is None:
            raise NotFoundError("The learner word does not exist.")
        if is_target:
            if word.status != "learning":
                raise ConflictError("Only learning words can be pinned as active targets.")
            if not word.is_target:
                pinned_count = int(
                    session.scalar(
                        select(func.count())
                        .select_from(UserWord)
                        .where(UserWord.user_id == user_id, UserWord.is_target.is_(True))
                    )
                    or 0
                )
                if pinned_count >= target_limit:
                    raise ConflictError(
                        f"You can pin at most {target_limit} target words. Unpin one first."
                    )
        word.is_target = is_target
        session.flush()
        response = word_response(word)
    return response


def is_meta_question(text: str) -> bool:
    """Return True for short messages or definitional questions that should not earn credit."""
    normalized = " ".join(text.strip().split())
    if not normalized:
        return True
    tokens = _WORD_TOKEN_RE.findall(normalized)
    if len(tokens) < META_MIN_MESSAGE_WORDS:
        return True
    return any(pattern.search(normalized) for pattern in _META_PATTERNS)


def _implicit_cooldown_elapsed(
    session: Session, user_word_id: int, moment: datetime, cooldown_hours: int
) -> bool:
    latest = session.scalar(
        select(ReviewLog.reviewed_at)
        .where(ReviewLog.user_word_id == user_word_id, ReviewLog.kind == "implicit_chat")
        .order_by(ReviewLog.reviewed_at.desc(), ReviewLog.id.desc())
        .limit(1)
    )
    if latest is None:
        return True
    return (moment - latest) >= timedelta(hours=cooldown_hours)


def apply_chat_usage_tracking(
    session: Session,
    user_id: int,
    content: str,
    moment: datetime,
    mastery_gain: float,
    cooldown_hours: int,
) -> list[str]:
    """Credit genuine chat usage of learning words and gate implicit Good FSRS reviews."""
    if is_meta_question(content):
        return []
    learning_words = list(
        session.scalars(
            select(UserWord).where(UserWord.user_id == user_id, UserWord.status == "learning")
        )
    )
    if not learning_words:
        return []
    by_lemma = {word.lemma: word for word in learning_words}
    found, _missing = match_targets(content, list(by_lemma))
    if not found:
        return []
    for lemma in found:
        word = by_lemma[lemma]
        word.mastery_weight = min(
            1.0, word.mastery_weight + (1.0 - word.mastery_weight) * mastery_gain
        )
        word.last_used_at = moment
        if not word.fsrs_card:
            fresh = new_card(moment)
            word.fsrs_card = fresh.card_json
            word.due = fresh.due
            word.state = fresh.state
        if _implicit_cooldown_elapsed(session, word.id, moment, cooldown_hours):
            scheduled = review_serialized_card(word.fsrs_card, 3, moment)
            word.fsrs_card = scheduled.card_json
            word.due = scheduled.due
            word.state = scheduled.state
            word.last_review = scheduled.last_review
            session.add(
                ReviewLog(
                    user_word=word,
                    rating=3,
                    reviewed_at=moment,
                    due_after=scheduled.due,
                    kind="implicit_chat",
                )
            )
    return found
