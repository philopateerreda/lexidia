"""Error-log-driven fix_sentence and choose_correct drill generation and grading."""

import random
import re
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.core.constants import DEFAULT_USER_ID, ErrorCategory
from backend.app.core.errors import ExternalServiceError, NotFoundError
from backend.app.llm.service import LLMService
from backend.app.models.faults import ErrorLog
from backend.app.schemas.faults import (
    FaultDrillAnswerRequest,
    FaultDrillAnswerResponse,
    FaultDrillItem,
    FaultDrillsResponse,
)
from backend.app.services.faults.stats import category_label


class _DrillChoicesPayload(BaseModel):
    prompt: str = Field(min_length=1, max_length=320)
    distractors: list[str] = Field(min_length=2, max_length=5)


class _DrillJudgePayload(BaseModel):
    correct: bool
    feedback: str = Field(min_length=1, max_length=400)


def normalize_answer(value: str) -> str:
    """Normalize punctuation, spacing, and casing for deterministic drill matching."""
    cleaned = " ".join(value.strip().split()).rstrip(".!?;:")
    return cleaned.lower()


def _fallback_choices(log: ErrorLog) -> tuple[str, list[str]]:
    prompt = f"Choose the natural phrasing that replaces '{log.original_span}':"
    candidates = [
        log.correction,
        log.original_span,
        f"{log.correction} with",
        f"the {log.correction}",
    ]
    unique = list(dict.fromkeys(item.strip() for item in candidates if item.strip()))
    return prompt, unique[:4]


def _build_choose_correct(log: ErrorLog, llm_service: LLMService) -> FaultDrillItem:
    prompt, fallback = _fallback_choices(log)
    distractors: list[str] = fallback[1:]
    try:
        generated = llm_service.complete_json(
            "fault_drill_choices",
            _DrillChoicesPayload,
            tier="fast",
            category=log.category,
            original_span=log.original_span,
            correction=log.correction,
            source_sentence=log.source_sentence or log.original_span,
        )
        prompt = generated.prompt.strip()
        distractors = [item.strip() for item in generated.distractors if item.strip()]
    except ExternalServiceError:
        pass
    options = [log.correction.strip()]
    for option in distractors:
        if normalize_answer(option) != normalize_answer(log.correction) and option not in options:
            options.append(option)
        if len(options) == 4:
            break
    if len(options) < 2 and normalize_answer(log.original_span) != normalize_answer(log.correction):
        options.append(log.original_span.strip())
    random.Random(log.id).shuffle(options)
    return FaultDrillItem(
        error_id=log.id,
        mode="choose_correct",
        category=ErrorCategory(log.category),
        category_label=category_label(log.category),
        prompt=prompt,
        context_sentence=log.source_sentence,
        choices=options,
    )


def generate_fault_drills(
    session: Session,
    llm_service: LLMService,
    user_id: int = DEFAULT_USER_ID,
    category: ErrorCategory | None = None,
    mode: Literal["mixed", "fix_sentence", "choose_correct"] = "mixed",
    limit: int = 8,
) -> FaultDrillsResponse:
    """Build fix_sentence and choose_correct drills from real recorded ErrorLog rows."""
    stmt = select(ErrorLog).where(ErrorLog.user_id == user_id)
    if category is not None:
        stmt = stmt.where(ErrorLog.category == category.value)
    logs = list(
        session.scalars(stmt.order_by(desc(ErrorLog.created_at), desc(ErrorLog.id)).limit(limit))
    )
    if not logs:
        return FaultDrillsResponse(has_errors=False, items=[])
    items: list[FaultDrillItem] = []
    for idx, log in enumerate(logs):
        resolved_mode = (
            ("fix_sentence" if idx % 2 == 0 else "choose_correct") if mode == "mixed" else mode
        )
        if resolved_mode == "choose_correct":
            items.append(_build_choose_correct(log, llm_service))
        else:
            items.append(
                FaultDrillItem(
                    error_id=log.id,
                    mode="fix_sentence",
                    category=ErrorCategory(log.category),
                    category_label=category_label(log.category),
                    prompt=f"Fix the highlighted phrase '{log.original_span}':",
                    context_sentence=log.source_sentence,
                    choices=[],
                )
            )
    return FaultDrillsResponse(has_errors=True, items=items)


def _corrected_sentence(log: ErrorLog) -> str | None:
    if not log.source_sentence:
        return None
    pattern = re.compile(re.escape(log.original_span), re.IGNORECASE)
    if not pattern.search(log.source_sentence):
        return None
    return pattern.sub(log.correction, log.source_sentence, count=1)


def grade_fault_drill_answer(
    session: Session,
    llm_service: LLMService,
    error_id: int,
    payload: FaultDrillAnswerRequest,
    user_id: int = DEFAULT_USER_ID,
) -> FaultDrillAnswerResponse:
    """Grade one drill attempt with normalized matching and optional fast-tier judge."""
    log = session.scalar(
        select(ErrorLog).where(ErrorLog.id == error_id, ErrorLog.user_id == user_id)
    )
    if log is None:
        raise NotFoundError("The requested drill error item was not found.")
    answer_norm = normalize_answer(payload.answer)
    expected_norm = normalize_answer(log.correction)
    full_sentence = _corrected_sentence(log)
    full_norm = normalize_answer(full_sentence) if full_sentence else ""
    if answer_norm == expected_norm or (full_norm and answer_norm == full_norm):
        return FaultDrillAnswerResponse(
            error_id=log.id,
            correct=True,
            expected_correction=log.correction,
            explanation=log.explanation,
            feedback="Exact match — clear and natural correction.",
        )
    if payload.mode == "fix_sentence" and answer_norm != normalize_answer(log.original_span):
        try:
            verdict = llm_service.complete_json(
                "fault_judge",
                _DrillJudgePayload,
                tier="fast",
                original_span=log.original_span,
                expected_correction=log.correction,
                learner_answer=payload.answer.strip(),
                source_sentence=log.source_sentence or log.original_span,
            )
            return FaultDrillAnswerResponse(
                error_id=log.id,
                correct=verdict.correct,
                expected_correction=log.correction,
                explanation=log.explanation,
                feedback=verdict.feedback,
            )
        except ExternalServiceError:
            pass
    return FaultDrillAnswerResponse(
        error_id=log.id,
        correct=False,
        expected_correction=log.correction,
        explanation=log.explanation,
        feedback=f"Try '{log.correction}' instead of '{log.original_span}'.",
    )
