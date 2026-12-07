"""Vocabulary calibration status, session start, and submission routes."""

from fastapi import APIRouter, Request
from fastapi import status as http_status

from backend.app.core.deps import CurrentUserDep, SessionDep
from backend.app.schemas.calibration import (
    CalibrationResultResponse,
    CalibrationSessionResponse,
    CalibrationStatusResponse,
    CalibrationSubmitRequest,
)
from backend.app.services.vocab.calibration import (
    get_calibration_status,
    start_calibration_session,
    submit_calibration,
)

router = APIRouter(prefix="/api/calibration", tags=["calibration"])


@router.get("/status", response_model=CalibrationStatusResponse)
def status(session: SessionDep, user: CurrentUserDep) -> CalibrationStatusResponse:
    """Return the local learner's current approximate CEFR calibration summary."""
    return get_calibration_status(session, user.id)


@router.post(
    "/sessions",
    response_model=CalibrationSessionResponse,
    status_code=http_status.HTTP_201_CREATED,
)
def start(
    session: SessionDep, user: CurrentUserDep, request: Request
) -> CalibrationSessionResponse:
    """Create a calibration session and return tokenized A2-C2 passages."""
    return start_calibration_session(session, request.app.state.settings.DATA_DIR, user.id)


@router.post("/{session_id}/submit", response_model=CalibrationResultResponse)
def submit(
    session: SessionDep,
    user: CurrentUserDep,
    request: Request,
    session_id: int,
    payload: CalibrationSubmitRequest,
) -> CalibrationResultResponse:
    """Store unknown/known words and compute an approximate CEFR estimate."""
    return submit_calibration(
        session,
        session_id,
        payload,
        request.app.state.settings.DATA_DIR,
        user.id,
    )
