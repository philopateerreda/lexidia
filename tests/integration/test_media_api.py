"""Integration tests for P3a secure subtitle/text uploads, word adding, and deletion."""

from fastapi.testclient import TestClient

from backend.app.core.config import PROJECT_ROOT, Settings
from backend.app.main import create_app
from scripts.migrate import upgrade


def test_media_upload_list_detail_add_and_delete(client: TestClient, settings: Settings) -> None:
    """Uploads store safely under UUID names, score words, add to deck, and delete cleanly."""
    srt_bytes = (PROJECT_ROOT / "tests" / "fixtures" / "media" / "sample.srt").read_bytes()
    uploaded = client.post(
        "/api/media",
        files={"file": ("../../evil/sample.srt", srt_bytes, "application/x-subrip")},
        data={"title": "Storm Harbor", "kind": "film"},
    )
    assert uploaded.status_code == 201
    media = uploaded.json()
    assert media["title"] == "Storm Harbor"
    assert media["kind"] == "film"
    assert media["original_filename"] == "sample.srt"
    assert media["words"]
    uploads = list((settings.DATA_DIR / "uploads").iterdir())
    assert len(uploads) == 1
    assert uploads[0].name != "sample.srt" and uploads[0].suffix == ".srt"

    listed = client.get("/api/media")
    assert listed.status_code == 200
    assert len(listed.json()["items"]) == 1

    chosen_ids = [item["id"] for item in media["words"][:2]]
    added = client.post(
        f"/api/media/{media['id']}/add-words",
        json={"word_ids": chosen_ids},
    )
    assert added.status_code == 200
    assert added.json()["added"] == 2

    words = client.get("/api/words", params={"status": "learning"}).json()["items"]
    assert all(word["source"] == "srt" and word["source_ref_id"] == media["id"] for word in words)

    detail = client.get(f"/api/media/{media['id']}")
    assert detail.status_code == 200
    assert sum(1 for item in detail.json()["words"] if item["in_deck"]) == 2

    deleted = client.delete(f"/api/media/{media['id']}")
    assert deleted.status_code == 204
    assert list((settings.DATA_DIR / "uploads").iterdir()) == []
    assert client.get(f"/api/media/{media['id']}").status_code == 404


def test_media_upload_rejects_bad_extensions_and_oversized_files(settings: Settings) -> None:
    """Unsupported file extensions and oversized uploads fail safely with 422."""
    tiny_limit = settings.model_copy(update={"MAX_UPLOAD_MB": 1})
    upgrade(tiny_limit.DATABASE_URL)
    with TestClient(create_app(tiny_limit)) as api_client:
        bad_ext = api_client.post(
            "/api/media",
            files={"file": ("script.exe", b"binary", "application/octet-stream")},
            data={"kind": "film"},
        )
        assert bad_ext.status_code == 422

        too_big = api_client.post(
            "/api/media",
            files={"file": ("huge.txt", b"a" * (1024 * 1024 + 50), "text/plain")},
            data={"kind": "text"},
        )
        assert too_big.status_code == 422
