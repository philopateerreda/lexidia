"""Process health route."""

from fastapi import APIRouter, Request

from backend.app.schemas.health import HealthResponse
from backend.app.services.system.health import get_health

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    """Return application version, provider name, and spaCy readiness."""
    return get_health(
        request.app.state.settings,
        request.app.state.spacy_model_loaded,
    )
