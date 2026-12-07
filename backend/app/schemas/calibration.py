"""Typed schemas for approximate vocabulary calibration sessions and results."""

from datetime import datetime

from pydantic import BaseModel, Field


class CalibrationToken(BaseModel):
    """Describe one rendered passage token and whether the learner can tap it."""

    text: str
    whitespace: str
    lemma: str | None
    is_selectable: bool
    cefr_level: str | None = None
    zipf_score: float | None = None
    in_deck: bool = False
    status: str | None = None


class CalibrationPassage(BaseModel):
    """Represent one leveled reading passage tokenized for word-tap calibration."""

    id: str
    title: str
    level_band: str
    text: str
    tokens: list[CalibrationToken]


class CalibrationSessionResponse(BaseModel):
    """Return a newly created calibration session and its tokenized passages."""

    session_id: int
    is_approximate: bool = True
    note: str
    passages: list[CalibrationPassage]


class CalibrationSubmitRequest(BaseModel):
    """Validate unknown lemmas tapped during one calibration session."""

    unknown_words: list[str] = Field(default_factory=list, max_length=500)
    passage_ids: list[str] | None = Field(default=None, max_length=20)


class CalibrationBandStat(BaseModel):
    """Summarize known and unknown vocabulary counts for one CEFR band."""

    level: str
    total: int
    known: int
    unknown: int


class CalibrationResultResponse(BaseModel):
    """Report saved vocabulary updates and the approximate CEFR estimate."""

    session_id: int
    cefr_estimate: str
    is_approximate: bool = True
    label: str
    note: str
    calibrated_at: datetime
    learning_added: int
    known_recorded: int
    unknown_words: list[str]
    known_count: int
    total_evaluated: int
    band_breakdown: list[CalibrationBandStat]


class CalibrationStatusResponse(BaseModel):
    """Expose the local learner's current approximate calibration summary."""

    cefr_estimate: str | None
    is_approximate: bool = True
    label: str | None
    calibrated_at: datetime | None
    note: str
