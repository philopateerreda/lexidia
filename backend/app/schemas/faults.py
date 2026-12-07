"""Typed schemas for silent fault analytics, milestones, and error-derived drills."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from backend.app.core.constants import ErrorCategory


class DetectedFaultItem(BaseModel):
    """Validate one structured error item produced by silent chat fault analysis."""

    category: ErrorCategory
    original_span: str = Field(min_length=1, max_length=240)
    correction: str = Field(min_length=1, max_length=240)
    explanation: str = Field(min_length=1, max_length=600)
    related_lemma: str | None = Field(default=None, max_length=255)


class FaultAnalysisResult(BaseModel):
    """Validate the top-level structured JSON response from fault analysis."""

    errors: list[DetectedFaultItem] = Field(default_factory=list, max_length=10)


class FaultCategoryStatResponse(BaseModel):
    """Serialize recurring category occurrence counts and streak progress."""

    category: ErrorCategory
    label: str
    occurrences: int
    clean_streak: int
    streak_target: int
    milestone_achieved: bool
    last_error_at: datetime | None


class FaultErrorItemResponse(BaseModel):
    """Serialize one recent recorded learner mistake."""

    id: int
    category: ErrorCategory
    category_label: str
    original_span: str
    correction: str
    explanation: str
    source_sentence: str | None
    related_lemma: str | None
    created_at: datetime


class MilestoneResponse(BaseModel):
    """Serialize one unlocked category recovery milestone."""

    id: int
    category: ErrorCategory
    category_label: str
    title: str
    description: str
    occurrences_before: int
    clean_streak: int
    achieved_at: datetime


class FaultSummaryResponse(BaseModel):
    """Aggregate category bars, recent mistakes, and milestones for the Faults page."""

    total_errors: int
    total_milestones: int
    streak_target: int
    min_occurrences: int
    categories: list[FaultCategoryStatResponse]
    recent_errors: list[FaultErrorItemResponse]
    milestones: list[MilestoneResponse]


class FaultDrillItem(BaseModel):
    """Serialize one personalized drill item derived from a stored error log."""

    error_id: int
    mode: Literal["fix_sentence", "choose_correct"]
    category: ErrorCategory
    category_label: str
    prompt: str
    context_sentence: str | None
    choices: list[str] = Field(default_factory=list)


class FaultDrillsResponse(BaseModel):
    """Return personalized fault drills built from real error history."""

    has_errors: bool
    items: list[FaultDrillItem]


class FaultDrillAnswerRequest(BaseModel):
    """Validate a learner answer submission for a fault drill."""

    mode: Literal["fix_sentence", "choose_correct"]
    answer: str = Field(min_length=1, max_length=400)


class FaultDrillAnswerResponse(BaseModel):
    """Report correctness, expected correction, and concise explanation."""

    error_id: int
    correct: bool
    expected_correction: str
    explanation: str
    feedback: str
