"""Dictionary, vocabulary, and review API golden-path integration tests."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

import backend.app.core.database as database
from backend.app.services.dictionary.importer import import_dictionary

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "dictionary" / "oxford.csv"


@pytest.fixture
def seeded_client(client: TestClient) -> Iterator[TestClient]:
    """Seed real Oxford fixture definitions into the running isolated app."""
    with database.SessionLocal() as session:
        import_dictionary(session, FIXTURE)
    yield client


def _add_run(client: TestClient) -> tuple[int, int]:
    lookup = client.get("/api/dictionary/lookup", params={"word": "running"}).json()
    entry_id = lookup["definitions"][0]["id"]
    response = client.post("/api/words", json={"lemma": "run", "dictionary_entry_id": entry_id})
    return response.json()["word"]["id"], entry_id


def test_lookup_phrase_fallback_search_and_idempotent_add(seeded_client: TestClient) -> None:
    """Inflections and phrases normalize, surface fallback works, and adds dedupe."""
    search = seeded_client.get("/api/dictionary/search", params={"q": "br"})
    assert search.status_code == 200
    assert search.json()["results"][0]["headword"] == "bright"
    phrase = seeded_client.get("/api/dictionary/lookup", params={"word": "picking up"}).json()
    assert phrase["lemma"] == "pick up"
    assert phrase["found"] is True
    word_id, _entry_id = _add_run(seeded_client)
    repeat = seeded_client.post("/api/words", json={"lemma": "running"})
    assert repeat.status_code == 201
    assert repeat.json()["created"] is False
    assert repeat.json()["word"]["id"] == word_id
    listed = seeded_client.get("/api/words").json()
    assert listed["total"] == 1
    assert listed["items"][0]["status"] == "learning"
    lookup = seeded_client.get("/api/dictionary/lookup", params={"word": "run"}).json()
    assert lookup["in_deck"] is True
    assert lookup["user_word_id"] == word_id


def test_review_persists_fsrs_log_and_ignore_remove_cascade(seeded_client: TestClient) -> None:
    """A real rating updates schedule/stats; ignored words leave due; delete cascades."""
    word_id, _entry_id = _add_run(seeded_client)
    queue = seeded_client.get("/api/review/due").json()
    assert queue["total_available"] == 1
    assert queue["items"][0]["intervals"] == {
        "again": "1m",
        "hard": "6m",
        "good": "10m",
        "easy": "8d",
    }
    reviewed = seeded_client.post(f"/api/review/{word_id}", json={"rating": 3})
    assert reviewed.status_code == 200
    assert reviewed.json()["word"]["last_review"] is not None
    assert reviewed.json()["stats"]["reviewed_today"] == 1
    with database.SessionLocal() as session:
        assert session.execute(text("SELECT rating, kind FROM review_logs")).all() == [
            (3, "manual")
        ]
    assert seeded_client.get("/api/review/due").json()["total_available"] == 0
    ignored = seeded_client.post(f"/api/words/{word_id}/ignore").json()
    assert ignored["status"] == "ignored" and ignored["due"] is None
    restored = seeded_client.put(f"/api/words/{word_id}/status", json={"status": "learning"}).json()
    assert restored["status"] == "learning" and restored["due"] is not None
    known = seeded_client.put(f"/api/words/{word_id}/status", json={"status": "known"}).json()
    assert known["status"] == "known" and known["due"] is None
    assert seeded_client.delete(f"/api/words/{word_id}").status_code == 204
    with database.SessionLocal() as session:
        assert session.execute(text("SELECT count(*) FROM review_logs")).scalar_one() == 0


def test_words_filters_pagination_and_validation(seeded_client: TestClient) -> None:
    """Words supports stable pages, text/status filters, and bounded validation."""
    _add_run(seeded_client)
    response = seeded_client.get(
        "/api/words", params={"q": "ru", "status": "learning", "page_size": 1}
    )
    assert response.json()["total"] == 1
    assert response.json()["pages"] == 1
    assert seeded_client.get("/api/words", params={"status": "ignored"}).json()["total"] == 0
    assert seeded_client.get("/api/words", params={"page": 0}).status_code == 422
    assert seeded_client.post("/api/review/1", json={"rating": 5}).status_code == 422
    too_long = seeded_client.get("/api/dictionary/lookup", params={"word": "one two three four"})
    assert too_long.status_code == 422


def test_future_media_and_character_routes_remain_absent(seeded_client: TestClient) -> None:
    """P2b routes exist without prematurely exposing P3a/P3b surfaces."""
    schema = seeded_client.get("/openapi.json").json()
    assert "/api/chat/sessions" in schema["paths"]
    assert "/api/stories" in schema["paths"]
    assert "/api/calibration/{session_id}/submit" in schema["paths"]
    assert "/api/chat/sessions/{session_id}/suggestions" in schema["paths"]
    assert "/api/words/{lemma}/contrast" in schema["paths"]
    assert "/api/words/{lemma}/scene" in schema["paths"]
    assert "/api/media" not in schema["paths"]
    assert "/api/characters" not in schema["paths"]
    assert seeded_client.get("/api/media").status_code == 404
    assert seeded_client.get("/api/characters").status_code == 404
