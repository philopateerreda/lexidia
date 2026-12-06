"""Deck creation, due filtering, persistent FSRS review, and daily limits."""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.constants import DEFAULT_USER_ID
from backend.app.core.database import write_transaction
from backend.app.core.errors import ConflictError, NotFoundError, ValidationFailed
from backend.app.models.dictionary import DictionaryEntry
from backend.app.models.user import utc_now
from backend.app.models.word import ReviewLog, UserWord
from backend.app.schemas.dictionary import (
    ReviewCard,
    ReviewQueueResponse,
    ReviewResponse,
    ReviewStats,
    WordAddRequest,
    WordAddResponse,
)
from backend.app.services.dictionary.search import normalize_lookup_word
from backend.app.services.flashcards.scheduler import (
    new_card,
    preview_intervals,
    review_serialized_card,
)
from backend.app.services.words.serializers import word_response

_REVIEW_QUEUE_LIMIT = 50


def _day_start(now: datetime) -> datetime:
    return now.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)


def _new_reviewed_today(session: Session, user_id: int, start: datetime) -> int:
    first_reviews = (
        select(
            ReviewLog.user_word_id,
            func.min(ReviewLog.reviewed_at).label("first_reviewed_at"),
        )
        .join(UserWord, UserWord.id == ReviewLog.user_word_id)
        .where(UserWord.user_id == user_id)
        .group_by(ReviewLog.user_word_id)
        .subquery()
    )
    statement = select(func.count()).where(first_reviews.c.first_reviewed_at >= start)
    return int(session.scalar(statement) or 0)


def get_review_stats(
    session: Session,
    user_id: int = DEFAULT_USER_ID,
    daily_new_limit: int = 20,
    now: datetime | None = None,
) -> ReviewStats:
    """Compute deck counters and the remaining UTC-day new-card allowance."""
    moment = now or utc_now()
    start = _day_start(moment)
    counts = dict(
        session.execute(
            select(UserWord.status, func.count())
            .where(UserWord.user_id == user_id)
            .group_by(UserWord.status)
        ).all()
    )
    due = session.scalar(
        select(func.count())
        .select_from(UserWord)
        .where(UserWord.user_id == user_id, UserWord.status == "learning", UserWord.due <= moment)
    )
    reviewed = session.scalar(
        select(func.count())
        .select_from(ReviewLog)
        .join(UserWord)
        .where(UserWord.user_id == user_id, ReviewLog.reviewed_at >= start)
    )
    new_reviewed = _new_reviewed_today(session, user_id, start)
    return ReviewStats(
        total=sum(counts.values()),
        learning=int(counts.get("learning", 0)),
        known=int(counts.get("known", 0)),
        ignored=int(counts.get("ignored", 0)),
        due=int(due or 0),
        reviewed_today=int(reviewed or 0),
        new_reviewed_today=new_reviewed,
        daily_new_limit=daily_new_limit,
        new_remaining=max(0, daily_new_limit - new_reviewed),
    )


def add_word(
    session: Session, payload: WordAddRequest, user_id: int = DEFAULT_USER_ID
) -> WordAddResponse:
    """Idempotently add a normalized learning word with a serialized FSRS card."""
    lemma, _surface = normalize_lookup_word(payload.lemma)
    with write_transaction(session):
        existing = session.scalar(
            select(UserWord).where(UserWord.user_id == user_id, UserWord.lemma == lemma)
        )
        if existing is not None:
            return WordAddResponse(word=word_response(existing), created=False)
        entry = None
        if payload.dictionary_entry_id is not None:
            entry = session.get(DictionaryEntry, payload.dictionary_entry_id)
            if entry is None:
                raise NotFoundError("The selected dictionary entry does not exist.")
        else:
            entry = session.scalar(
                select(DictionaryEntry).where(DictionaryEntry.headword_lower == lemma).limit(1)
            )
        card = new_card()
        word = UserWord(
            user_id=user_id,
            lemma=lemma,
            dictionary_entry_id=entry.id if entry else None,
            dictionary_entry=entry,
            pos=payload.pos or (entry.pos if entry else None),
            status="learning",
            source=payload.source,
            source_ref_id=payload.source_ref_id,
            context_sentence=payload.context_sentence
            or (entry.example_sentence if entry else None),
            fsrs_card=card.card_json,
            due=card.due,
            state=card.state,
            last_review=None,
        )
        session.add(word)
        session.flush()
        response = WordAddResponse(word=word_response(word), created=True)
    return response


def _review_card(word: UserWord, now: datetime) -> ReviewCard:
    if not word.fsrs_card or not word.due:
        raise ValidationFailed("A learning word must have an FSRS card and due date.")
    entry = word.dictionary_entry
    return ReviewCard(
        user_word_id=word.id,
        lemma=word.lemma,
        pos=word.pos or (entry.pos if entry else None),
        definition=entry.definition if entry else None,
        example_sentence=entry.example_sentence if entry else None,
        context_sentence=word.context_sentence or (entry.example_sentence if entry else None),
        cefr_level=entry.cefr_level if entry else None,
        ipa=entry.ipa if entry else None,
        due=word.due,
        intervals=preview_intervals(word.fsrs_card, now),
    )


def get_due_queue(
    session: Session,
    user_id: int = DEFAULT_USER_ID,
    daily_new_limit: int = 20,
    now: datetime | None = None,
) -> ReviewQueueResponse:
    """Return learning cards due now, throttling only unseen cards by daily limit."""
    moment = now or utc_now()
    words = list(
        session.scalars(
            select(UserWord)
            .where(
                UserWord.user_id == user_id, UserWord.status == "learning", UserWord.due <= moment
            )
            .order_by(UserWord.due, UserWord.id)
        )
    )
    stats = get_review_stats(session, user_id, daily_new_limit, moment)
    new_used = 0
    eligible: list[UserWord] = []
    for word in words:
        if word.last_review is None:
            if new_used >= stats.new_remaining:
                continue
            new_used += 1
        eligible.append(word)
    return ReviewQueueResponse(
        items=[_review_card(word, moment) for word in eligible[:_REVIEW_QUEUE_LIMIT]],
        total_available=len(eligible),
        stats=stats,
    )


def review_word(
    session: Session,
    user_word_id: int,
    rating: int,
    user_id: int = DEFAULT_USER_ID,
    daily_new_limit: int = 20,
    now: datetime | None = None,
) -> ReviewResponse:
    """Persist one real FSRS rating, denormalized schedule, and review log."""
    moment = now or utc_now()
    with write_transaction(session):
        word = session.scalar(
            select(UserWord).where(UserWord.id == user_word_id, UserWord.user_id == user_id)
        )
        if word is None:
            raise NotFoundError("The learner word does not exist.")
        if word.status != "learning" or not word.fsrs_card:
            raise ConflictError("Only learning words with FSRS cards can be reviewed.")
        if word.due is not None and word.due > moment:
            raise ConflictError("This card is not due yet.")
        if (
            word.last_review is None
            and _new_reviewed_today(session, user_id, _day_start(moment)) >= daily_new_limit
        ):
            raise ConflictError("The daily new-card limit has been reached.")
        result = review_serialized_card(word.fsrs_card, rating, moment)
        word.fsrs_card = result.card_json
        word.due = result.due
        word.state = result.state
        word.last_review = result.last_review
        session.add(
            ReviewLog(user_word=word, rating=rating, reviewed_at=moment, due_after=result.due)
        )
        session.flush()
        response = word_response(word)
    return ReviewResponse(
        word=response,
        stats=get_review_stats(session, user_id, daily_new_limit, moment),
    )
