"""Real FSRS 6.3.4 scheduling and serialization behavior through the sole adapter."""

from datetime import UTC, datetime, timedelta

import pytest

from backend.app.core.errors import ValidationFailed
from backend.app.services.flashcards.scheduler import (
    load_card,
    new_card,
    preview_intervals,
    review_serialized_card,
)

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


def test_new_card_uses_library_serialization_and_immediate_due() -> None:
    """A new card has Learning state, no review, and a library JSON round trip."""
    result = new_card(NOW)
    card = load_card(result.card_json)
    assert result.due == NOW
    assert result.last_review is None
    assert result.state == card.state.value == 1
    assert card.to_json() == result.card_json


@pytest.mark.parametrize(
    ("rating", "delta"),
    [
        (1, timedelta(minutes=1)),
        (2, timedelta(seconds=330)),
        (3, timedelta(minutes=10)),
        (4, timedelta(days=8)),
    ],
)
def test_ratings_match_inspected_fsrs_learning_steps(rating: int, delta: timedelta) -> None:
    """Again/Hard/Good/Easy use real FSRS due dates and persisted review time."""
    result = review_serialized_card(new_card(NOW).card_json, rating, NOW)
    assert result.due == NOW + delta
    assert result.last_review == NOW
    assert load_card(result.card_json).due == result.due


def test_previews_are_isolated_and_match_real_ratings() -> None:
    """Previewing all ratings does not mutate the original serialized card."""
    original = new_card(NOW).card_json
    intervals = preview_intervals(original, NOW)
    assert intervals == {"again": "1m", "hard": "6m", "good": "10m", "easy": "8d"}
    assert load_card(original).last_review is None


def test_invalid_card_and_rating_are_domain_errors() -> None:
    """Malformed persisted state never reaches handwritten scheduling behavior."""
    with pytest.raises(ValidationFailed):
        load_card("not-json")
    with pytest.raises(ValidationFailed):
        review_serialized_card(new_card(NOW).card_json, 9, NOW)
