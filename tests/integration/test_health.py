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


def test_p4c_api_surface_matches_complete_specification(client: TestClient) -> None:
    """Every specified P4c API endpoint exists with dev-only routes absent in test mode."""
    schema = client.get("/openapi.json")
    assert schema.status_code == 200
    assert set(schema.json()["paths"]) == {
        "/api/health",
        "/api/dictionary/search",
        "/api/dictionary/lookup",
        "/api/words",
        "/api/words/{word_id}/status",
        "/api/words/{word_id}/target",
        "/api/words/{word_id}/ignore",
        "/api/words/{word_id}",
        "/api/words/{lemma}/contrast",
        "/api/words/{lemma}/scene",
        "/api/words/{lemma}/images",
        "/api/words/{lemma}/images/{image_id}/select",
        "/api/images/{image_id}/file",
        "/api/review/due",
        "/api/review/stats",
        "/api/review/{word_id}",
        "/api/chat/sessions",
        "/api/chat/sessions/{session_id}",
        "/api/chat/sessions/{session_id}/messages",
        "/api/chat/sessions/{session_id}/suggestions",
        "/api/chat/sessions/{session_id}/character",
        "/api/stories",
        "/api/calibration/status",
        "/api/calibration/sessions",
        "/api/calibration/{session_id}/submit",
        "/api/media",
        "/api/media/{media_id}",
        "/api/media/{media_id}/add-words",
        "/api/media/{media_id}/summarize",
        "/api/characters",
        "/api/characters/{character_id}",
        "/api/faults/summary",
        "/api/faults/drills",
        "/api/faults/drills/{error_id}/answer",
        "/api/wordmap/{lemma}",
        "/api/phonetics/chart",
        "/api/phonetics/pronounce/{word}",
        "/api/phonetics/drills/symbol-match",
        "/api/phonetics/drills/minimal-pairs",
    }
    assert client.get("/docs").status_code == 200
    missing = client.get("/dev/styleguide")
    assert missing.status_code == 404
    assert missing.json() == {"error": {"code": "http_error", "message": "Not Found"}}
