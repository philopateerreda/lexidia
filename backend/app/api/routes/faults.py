"""Fault summary, milestone showcase, and personalized drill endpoints."""

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request

from backend.app.core.constants import ErrorCategory
from backend.app.core.deps import CurrentUserDep, SessionDep
from backend.app.schemas.faults import (
    FaultDrillAnswerRequest,
    FaultDrillAnswerResponse,
    FaultDrillsResponse,
    FaultSummaryResponse,
)
from backend.app.services.faults.drills import generate_fault_drills, grade_fault_drill_answer
from backend.app.services.faults.stats import get_faults_summary

router = APIRouter(prefix="/api/faults", tags=["faults"])


@router.get("/summary", response_model=FaultSummaryResponse)
def summary(session: SessionDep, user: CurrentUserDep) -> FaultSummaryResponse:
    """Return recurring category stats, recent errors, and milestones."""
    return get_faults_summary(session, user.id)


@router.get("/drills", response_model=FaultDrillsResponse)
def drills(
    session: SessionDep,
    user: CurrentUserDep,
    request: Request,
    category: ErrorCategory | None = None,
    mode: Literal["mixed", "fix_sentence", "choose_correct"] = "mixed",
    limit: Annotated[int, Query(ge=1, le=20)] = 8,
) -> FaultDrillsResponse:
    """Generate personalized fix-sentence and multiple-choice drills from error history."""
    return generate_fault_drills(
        session,
        request.app.state.llm_service,
        user.id,
        category=category,
        mode=mode,
        limit=limit,
    )


@router.post("/drills/{error_id}/answer", response_model=FaultDrillAnswerResponse)
def submit_answer(
    session: SessionDep,
    user: CurrentUserDep,
    request: Request,
    error_id: int,
    payload: FaultDrillAnswerRequest,
) -> FaultDrillAnswerResponse:
    """Evaluate a drill response and return expected correction plus explanation."""
    return grade_fault_drill_answer(
        session,
        request.app.state.llm_service,
        error_id,
        payload,
        user.id,
    )
