"""Health API and single-user lifespan integration tests."""

from fastapi.testclient import TestClient

import backend.app.core.database as database
from backend.app.core.constants import APP_VERSION, DEFAULT_USER_ID
from backend.app.models.user import User
from backend.app.nlp.engine import is_nlp_loaded


def test_health_and_default_user(client: TestClient) -> None:
    """Health exposes only safe state and startup creates exactly local user ID 1."""
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "version": APP_VERSION,
        "llm_provider": "mock",
        "spacy_model_loaded": is_nlp_loaded(),
    }
    with database.SessionLocal() as session:
        assert session.get(User, DEFAULT_USER_ID).username == "local"
        assert session.query(User).count() == 1


def test_only_p0_api_is_available(client: TestClient) -> None:
    """No future-phase route or dead HTML endpoint is exposed in P0."""
    schema = client.get("/openapi.json")
    assert schema.status_code == 200
    assert set(schema.json()["paths"]) == {"/api/health"}
    assert client.get("/docs").status_code == 200
    missing = client.get("/api/dictionary/search")
    assert missing.status_code == 404
    assert missing.json() == {"error": {"code": "http_error", "message": "Not Found"}}
