"""Unit tests for pure P4a milestone decisions, mastery penalties, and drill helpers."""

from backend.app.services.faults.analyzer import should_analyze_message
from backend.app.services.faults.drills import normalize_answer
from backend.app.services.faults.stats import (
    compute_mastery_penalty,
    is_milestone_eligible,
    next_category_stat_values,
)


def test_compute_mastery_penalty_bounds() -> None:
    """Mastery penalty scales multiplicatively and remains in [0.0, 1.0]."""
    assert compute_mastery_penalty(0.8) == 0.6
    assert compute_mastery_penalty(0.0) == 0.0
    assert compute_mastery_penalty(2.0, factor=0.75) == 1.0


def test_streak_and_milestone_eligibility_pure_functions() -> None:
    """Pure streak decisions increment on clean messages and trigger once at threshold."""
    assert next_category_stat_values(2, 4, 1) == (3, 0)
    assert next_category_stat_values(3, 4, 0) == (3, 5)
    assert is_milestone_eligible(2, 15, False) is False
    assert is_milestone_eligible(3, 14, False) is False
    assert is_milestone_eligible(3, 15, True) is False
    assert is_milestone_eligible(3, 15, False) is True


def test_should_analyze_message_skips_short_turns() -> None:
    """Short greetings skip background fault analysis."""
    assert should_analyze_message("hi") is False
    assert should_analyze_message("Thank you!") is False
    assert should_analyze_message("Yesterday I walked through the quiet station.") is True


def test_normalize_drill_answer_strips_punctuation() -> None:
    """Answer normalizer folds spacing, casing, and trailing punctuation."""
    assert normalize_answer("  Depend On. ") == "depend on"
