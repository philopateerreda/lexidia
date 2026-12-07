"""Integration tests for P2b chat suggestions, synonym contrast, and mental scene APIs."""

from fastapi.testclient import TestClient


def test_p2b_suggestions_and_word_insights_api(client: TestClient) -> None:
    """Suggestions validate pool membership; contrast and scene return structured schemas."""
    chat = client.post("/api/chat/sessions", json={"mode": "free"}).json()
    empty_suggestions = client.get(f"/api/chat/sessions/{chat['id']}/suggestions")
    assert empty_suggestions.status_code == 200
    assert empty_suggestions.json()["source"] == "empty"
    assert empty_suggestions.json()["items"] == []

    for lemma in ("curious", "resilient", "morning"):
        client.post("/api/words", json={"lemma": lemma, "source": "manual"})

    suggestions = client.get(f"/api/chat/sessions/{chat['id']}/suggestions")
    assert suggestions.status_code == 200
    payload = suggestions.json()
    assert payload["source"] == "llm"
    assert {item["lemma"] for item in payload["items"]} == {"curious", "resilient", "morning"}
    assert all(item["hint"] for item in payload["items"])

    contrast = client.post("/api/words/curious/contrast", json={"compare_with": "inquisitive"})
    assert contrast.status_code == 200
    contrast_data = contrast.json()
    assert contrast_data["lemma"] == "curious"
    assert "inquisitive" in contrast_data["compared_with"]
    assert len(contrast_data["entries"]) >= 2

    scene = client.post("/api/words/curious/scene")
    assert scene.status_code == 200
    scene_data = scene.json()
    assert scene_data["lemma"] == "curious"
    assert scene_data["scene_title"] and scene_data["visualization_prompts"]

    missing_chat = client.get("/api/chat/sessions/9999/suggestions")
    assert missing_chat.status_code == 404
