"""The sole adapter to the pinned fsrs 6.3.4 scheduler and serialization."""

from dataclasses import dataclass
from datetime import UTC, datetime

from fsrs import Card, Rating, Scheduler

from backend.app.core.errors import ValidationFailed


@dataclass(frozen=True, slots=True)
class SchedulingResult:
    """Contain persistable values produced by the real FSRS scheduler."""

    card_json: str
    due: datetime
    state: int
    last_review: datetime | None


def _now() -> datetime:
    return datetime.now(UTC)


def new_card(now: datetime | None = None) -> SchedulingResult:
    """Create and serialize a real FSRS card due immediately."""
    moment = now or _now()
    card = Card(due=moment)
    return SchedulingResult(
        card_json=card.to_json(), due=card.due, state=card.state.value, last_review=None
    )


def load_card(card_json: str) -> Card:
    """Deserialize with fsrs itself and map malformed state to a safe domain error."""
    try:
        return Card.from_json(card_json)
    except (KeyError, TypeError, ValueError) as error:
        raise ValidationFailed("The stored FSRS card is invalid.") from error


def review_serialized_card(
    card_json: str, rating: int, now: datetime | None = None
) -> SchedulingResult:
    """Apply one Again/Hard/Good/Easy rating through Scheduler.review_card."""
    moment = now or _now()
    card = load_card(card_json)
    try:
        updated, _review_log = Scheduler(enable_fuzzing=False).review_card(
            card, Rating(rating), review_datetime=moment
        )
    except ValueError as error:
        raise ValidationFailed("The FSRS rating or card state is invalid.") from error
    return SchedulingResult(
        card_json=updated.to_json(),
        due=updated.due,
        state=updated.state.value,
        last_review=updated.last_review or moment,
    )


def _format_interval(seconds: float) -> str:
    if seconds >= 86_400:
        return f"{max(1, round(seconds / 86_400))}d"
    if seconds >= 3_600:
        return f"{max(1, round(seconds / 3_600))}h"
    return f"{max(1, round(seconds / 60))}m"


def preview_intervals(card_json: str, now: datetime | None = None) -> dict[str, str]:
    """Preview each rating by scheduling an isolated copy through real FSRS."""
    moment = now or _now()
    intervals: dict[str, str] = {}
    for rating in Rating:
        result = review_serialized_card(card_json, rating.value, moment)
        intervals[rating.name.lower()] = _format_interval((result.due - moment).total_seconds())
    return intervals
