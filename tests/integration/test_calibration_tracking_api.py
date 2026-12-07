"""Integration tests for P2a calibration, target pinning, and chat mastery APIs."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app
from scripts.migrate import upgrade


def test_calibration_api_end_to_end(client: TestClient) -> None:
    """Calibration status, session start, and submission persist CEFR and deck words."""
    initial = client.get("/api/calibration/status")
    assert initial.status_code == 200
    assert initial.json()["cefr_estimate"] is None

    started = client.post("/api/calibration/sessions")
    assert started.status_code == 201
    session_payload = started.json()
    assert len(session_payload["passages"]) == 3

    submitted = client.post(
        f"/api/calibration/{session_payload['session_id']}/submit",
        json={"unknown_words": ["epistemic", "anomalies"]},
    )
    assert submitted.status_code == 200
    result = submitted.json()
    assert result["is_approximate"] is True
    assert result["label"].startswith("Approx. ")
    assert result["learning_added"] == 2
    assert result["known_recorded"] > 20

    status = client.get("/api/calibration/status")
    assert status.status_code == 200
    assert status.json()["cefr_estimate"] == result["cefr_estimate"]
    assert status.json()["calibrated_at"] is not None

    sessions = client.get("/api/chat/sessions")
    assert sessions.status_code == 200
    assert sessions.json()["items"] == []


def test_target_pinning_and_chat_mastery_api(settings: Settings) -> None:
    """Target limits, meta-question guard, used_targets chips, and implicit reviews work."""
    limited = settings.model_copy(update={"TARGET_WORD_LIMIT": 1})
    upgrade(limited.DATABASE_URL)
    with TestClient(create_app(limited)) as api_client:
        w1 = api_client.post("/api/words", json={"lemma": "resilient"}).json()["word"]
        w2 = api_client.post("/api/words", json={"lemma": "curious"}).json()["word"]

        pin_1 = api_client.put(f"/api/words/{w1['id']}/target", json={"is_target": True})
        assert pin_1.status_code == 200 and pin_1.json()["is_target"] is True
        pin_2 = api_client.put(f"/api/words/{w2['id']}/target", json={"is_target": True})
        assert pin_2.status_code == 409

        pinned_list = api_client.get("/api/words", params={"is_target": "true"})
        assert pinned_list.status_code == 200
        assert [item["lemma"] for item in pinned_list.json()["items"]] == ["resilient"]

        chat_session = api_client.post("/api/chat/sessions", json={"mode": "free"}).json()
        meta_exchange = api_client.post(
            f"/api/chat/sessions/{chat_session['id']}/messages",
            json={"content": "What does resilient mean?"},
        )
        assert meta_exchange.status_code == 200
        assert meta_exchange.json()["user_message"]["meta"] == {}

        genuine_exchange = api_client.post(
            f"/api/chat/sessions/{chat_session['id']}/messages",
            json={"content": "I stayed resilient even when the project became difficult."},
        )
        assert genuine_exchange.status_code == 200
        assert genuine_exchange.json()["user_message"]["meta"]["used_targets"] == ["resilient"]

        lookup = api_client.get("/api/dictionary/lookup", params={"word": "resilient"}).json()
        assert lookup["is_target"] is True
        assert lookup["mastery_weight"] > 0.2
        assert lookup["last_used_at"] is not None

        stats = api_client.get("/api/review/stats").json()
        assert stats["reviewed_today"] == 1
        assert stats["due"] == 1  # only curious remains due immediately


def test_p2a_calibration_session_validation(client: TestClient, tmp_path: Path) -> None:
    """Wrong session mode or unknown session returns a safe domain error."""
    free_session = client.post("/api/chat/sessions", json={"mode": "free"}).json()
    wrong_mode = client.post(
        f"/api/calibration/{free_session['id']}/submit", json={"unknown_words": []}
    )
    assert wrong_mode.status_code == 422
    missing = client.post("/api/calibration/9999/submit", json={"unknown_words": []})
    assert missing.status_code == 404
