"""Pure fault-analytics decisions, streak milestone tracking, and summary queries."""

from collections import Counter
from datetime import datetime

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.core.constants import (
    DEFAULT_USER_ID,
    MASTERY_PENALTY_FACTOR,
    MILESTONE_CLEAN_MESSAGES,
    MILESTONE_MIN_OCCURRENCES,
    ErrorCategory,
)
from backend.app.models.faults import ErrorCategoryStat, ErrorLog, Milestone
from backend.app.models.user import utc_now
from backend.app.schemas.faults import (
    FaultCategoryStatResponse,
    FaultErrorItemResponse,
    FaultSummaryResponse,
    MilestoneResponse,
)

CATEGORY_LABELS: dict[str, str] = {
    ErrorCategory.PREPOSITION.value: "Prepositions",
    ErrorCategory.ARTICLE.value: "Articles",
    ErrorCategory.VERB_TENSE.value: "Verb tense",
    ErrorCategory.SUBJECT_VERB_AGREEMENT.value: "Subject-verb agreement",
    ErrorCategory.WORD_CHOICE.value: "Word choice",
    ErrorCategory.COLLOCATION.value: "Collocations",
    ErrorCategory.WORD_ORDER.value: "Word order",
    ErrorCategory.PLURAL_COUNTABLE.value: "Plurals & countables",
    ErrorCategory.SPELLING.value: "Spelling",
    ErrorCategory.REGISTER.value: "Register & tone",
    ErrorCategory.OTHER.value: "Other mechanics",
}


def category_label(category: str | ErrorCategory) -> str:
    """Return a crisp human-readable label for a fixed ErrorCategory value."""
    key = category.value if isinstance(category, ErrorCategory) else str(category)
    return CATEGORY_LABELS.get(key, key.replace("_", " ").capitalize())


def compute_mastery_penalty(current_weight: float, factor: float = MASTERY_PENALTY_FACTOR) -> float:
    """Apply a bounded multiplicative penalty to a deck word's mastery weight."""
    return round(max(0.0, min(1.0, float(current_weight) * factor)), 4)


def next_category_stat_values(
    occurrences: int,
    clean_streak: int,
    errors_in_message: int,
) -> tuple[int, int]:
    """Compute next `(occurrences, clean_streak)` deterministically for one message."""
    if errors_in_message > 0:
        return occurrences + errors_in_message, 0
    return occurrences, clean_streak + 1


def is_milestone_eligible(
    occurrences: int,
    clean_streak: int,
    already_awarded: bool,
) -> bool:
    """Decide whether a category qualifies for its one-time recovery milestone."""
    return (
        not already_awarded
        and occurrences >= MILESTONE_MIN_OCCURRENCES
        and clean_streak >= MILESTONE_CLEAN_MESSAGES
    )


def _award_milestone_if_eligible(
    session: Session,
    stat: ErrorCategoryStat,
    awarded: set[str],
    timestamp: datetime,
) -> Milestone | None:
    if not is_milestone_eligible(stat.occurrences, stat.clean_streak, stat.category in awarded):
        return None
    label = category_label(stat.category)
    milestone = Milestone(
        user_id=stat.user_id,
        category=stat.category,
        title=f"{label} mastered",
        description=(
            f"{stat.clean_streak} clean chat messages without {label.lower()} errors "
            f"after {stat.occurrences} logged occurrences."
        ),
        occurrences_before=stat.occurrences,
        clean_streak=stat.clean_streak,
        achieved_at=timestamp,
    )
    session.add(milestone)
    awarded.add(stat.category)
    return milestone


def apply_message_fault_outcomes(
    session: Session,
    user_id: int,
    detected_categories: list[str],
    now: datetime | None = None,
) -> list[Milestone]:
    """Update category occurrence/clean-streak counters and award eligible milestones."""
    timestamp = now or utc_now()
    counts = Counter(detected_categories)
    stats_by_cat = {
        row.category: row
        for row in session.scalars(
            select(ErrorCategoryStat).where(ErrorCategoryStat.user_id == user_id)
        )
    }
    awarded = set(session.scalars(select(Milestone.category).where(Milestone.user_id == user_id)))
    for category, count in counts.items():
        stat = stats_by_cat.get(category)
        if stat is None:
            stat = ErrorCategoryStat(
                user_id=user_id,
                category=category,
                occurrences=0,
                clean_streak=0,
            )
            session.add(stat)
            stats_by_cat[category] = stat
        stat.occurrences, stat.clean_streak = next_category_stat_values(
            stat.occurrences or 0, stat.clean_streak or 0, count
        )
        stat.last_error_at = timestamp
        stat.updated_at = timestamp

    new_milestones: list[Milestone] = []
    for category, stat in stats_by_cat.items():
        if category not in counts:
            stat.occurrences, stat.clean_streak = next_category_stat_values(
                stat.occurrences, stat.clean_streak, 0
            )
            stat.updated_at = timestamp
        milestone = _award_milestone_if_eligible(session, stat, awarded, timestamp)
        if milestone is not None:
            new_milestones.append(milestone)
    return new_milestones


def _stat_response(stat: ErrorCategoryStat, awarded: set[str]) -> FaultCategoryStatResponse:
    return FaultCategoryStatResponse(
        category=ErrorCategory(stat.category),
        label=category_label(stat.category),
        occurrences=stat.occurrences,
        clean_streak=stat.clean_streak,
        streak_target=MILESTONE_CLEAN_MESSAGES,
        milestone_achieved=stat.category in awarded,
        last_error_at=stat.last_error_at,
    )


def _error_response(log: ErrorLog) -> FaultErrorItemResponse:
    return FaultErrorItemResponse(
        id=log.id,
        category=ErrorCategory(log.category),
        category_label=category_label(log.category),
        original_span=log.original_span,
        correction=log.correction,
        explanation=log.explanation,
        source_sentence=log.source_sentence,
        related_lemma=log.related_lemma,
        created_at=log.created_at,
    )


def _milestone_response(item: Milestone) -> MilestoneResponse:
    return MilestoneResponse(
        id=item.id,
        category=ErrorCategory(item.category),
        category_label=category_label(item.category),
        title=item.title,
        description=item.description,
        occurrences_before=item.occurrences_before,
        clean_streak=item.clean_streak,
        achieved_at=item.achieved_at,
    )


def get_faults_summary(
    session: Session,
    user_id: int = DEFAULT_USER_ID,
) -> FaultSummaryResponse:
    """Return recurring category stats, recent logged mistakes, and milestones."""
    stats = list(
        session.scalars(
            select(ErrorCategoryStat)
            .where(ErrorCategoryStat.user_id == user_id)
            .order_by(desc(ErrorCategoryStat.occurrences), ErrorCategoryStat.category.asc())
        )
    )
    milestones = list(
        session.scalars(
            select(Milestone)
            .where(Milestone.user_id == user_id)
            .order_by(desc(Milestone.achieved_at), desc(Milestone.id))
        )
    )
    awarded = {item.category for item in milestones}
    recent_logs = list(
        session.scalars(
            select(ErrorLog)
            .where(ErrorLog.user_id == user_id)
            .order_by(desc(ErrorLog.created_at), desc(ErrorLog.id))
            .limit(25)
        )
    )
    return FaultSummaryResponse(
        total_errors=sum(stat.occurrences for stat in stats),
        total_milestones=len(milestones),
        streak_target=MILESTONE_CLEAN_MESSAGES,
        min_occurrences=MILESTONE_MIN_OCCURRENCES,
        categories=[_stat_response(stat, awarded) for stat in stats if stat.occurrences > 0],
        recent_errors=[_error_response(log) for log in recent_logs],
        milestones=[_milestone_response(item) for item in milestones],
    )
