"""Pure health-response construction."""

from backend.app.core.config import Settings
from backend.app.core.constants import APP_VERSION
from backend.app.schemas.health import HealthResponse


def get_health(settings: Settings, spacy_model_loaded: bool) -> HealthResponse:
    """Build the readiness payload from explicit, non-secret process state."""
    return HealthResponse(
        status="ok",
        version=APP_VERSION,
        llm_provider=settings.LLM_PROVIDER,
        spacy_model_loaded=spacy_model_loaded,
    )
