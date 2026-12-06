"""Health endpoint response contract."""

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    """Describe process readiness without exposing configuration secrets."""

    model_config = ConfigDict(extra="forbid")

    status: str
    version: str
    llm_provider: str
    spacy_model_loaded: bool
