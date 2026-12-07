"""Integration tests for P3b media summary, media-linked chat, and character CRUD."""

from fastapi.testclient import TestClient

from backend.app.core.config import PROJECT_ROOT


def test_p3b_media_summarize_characters_and_media_chat(client: TestClient) -> None:
    """Summarize saves summary, custom characters support CRUD, and media chat links both."""
    chars = client.get("/api/characters")
    assert chars.status_code == 200
    builtins = chars.json()["items"]
    assert len(builtins) == 3
    assert all(item["is_builtin"] for item in builtins)
    assert client.delete(f"/api/characters/{builtins[0]['id']}").status_code == 409

    created_char = client.post(
        "/api/characters",
        json={
            "name": "Aria · Debate Coach",
            "profile": {
                "role": "Structured debate mentor",
                "personality": "Sharp and encouraging.",
                "speaking_style": "Crisp challenges.",
                "correction_style": "direct",
                "sample_greeting": "Give me your strongest argument.",
                "voice_lang": "en-US",
                "voice_rate": 1.0,
            },
        },
    )
    assert created_char.status_code == 201
    char_id = created_char.json()["id"]

    srt_bytes = (PROJECT_ROOT / "tests" / "fixtures" / "media" / "sample.srt").read_bytes()
    media = client.post(
        "/api/media",
        files={"file": ("sample.srt", srt_bytes, "text/plain")},
        data={"title": "Storm Harbor", "kind": "film"},
    ).json()

    summarized = client.post(f"/api/media/{media['id']}/summarize")
    assert summarized.status_code == 200
    summary = summarized.json()["summary"]
    assert summary["synopsis"] and summary["themes"] and summary["tone"]

    chat = client.post(
        "/api/chat/sessions",
        json={"mode": "media", "character_id": char_id, "media_source_id": media["id"]},
    )
    assert chat.status_code == 201
    chat_data = chat.json()
    assert chat_data["character_id"] == char_id
    assert chat_data["media_source_id"] == media["id"]
    assert chat_data["media_title"] == "Storm Harbor"

    replied = client.post(
        f"/api/chat/sessions/{chat_data['id']}/messages",
        json={"content": "I liked how the crew handled pressure in that storm."},
    )
    assert replied.status_code == 200

    switched = client.put(
        f"/api/chat/sessions/{chat_data['id']}/character",
        json={"character_id": builtins[0]["id"]},
    )
    assert switched.status_code == 200
    assert switched.json()["character_id"] == builtins[0]["id"]

    assert client.delete(f"/api/characters/{char_id}").status_code == 204
