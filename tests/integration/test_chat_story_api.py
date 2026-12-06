"""End-to-end P1b chat persistence, failure, history, and story API tests."""

from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app
from scripts.migrate import upgrade
from tests.llm_fakes import SequenceProvider


def test_chat_session_message_and_metadata_persistence(client: TestClient) -> None:
    """A mock exchange persists both roles, provenance metadata, title, and list counts."""
    assert client.get("/api/chat/sessions").json() == {"items": []}
    created = client.post("/api/chat/sessions", json={"title": "  ", "mode": "free"})
    assert created.status_code == 201
    session_id = created.json()["id"]
    assert created.json()["title"] == "New conversation"
    exchange = client.post(
        f"/api/chat/sessions/{session_id}/messages",
        json={"content": "I want to practice **precise** English."},
    )
    assert exchange.status_code == 200, exchange.text
    payload = exchange.json()
    assert payload["user_message"]["role"] == "user"
    assert payload["assistant_message"]["role"] == "assistant"
    assert "precise" in payload["assistant_message"]["content"]
    assert payload["assistant_message"]["meta"]["provider"] == "mock"
    assert payload["assistant_message"]["meta"]["tier"] == "fast"
    assert payload["session"]["message_count"] == 2
    assert payload["session"]["title"].startswith("I want to practice")
    detail = client.get(f"/api/chat/sessions/{session_id}")
    detail.raise_for_status()
    assert [item["role"] for item in detail.json()["messages"]] == ["user", "assistant"]
    listed = client.get("/api/chat/sessions").json()["items"]
    assert len(listed) == 1 and listed[0]["message_count"] == 2


def test_chat_validation_not_found_and_whitespace_errors(client: TestClient) -> None:
    """Invalid modes/messages and unknown sessions use honest 404/422 envelopes."""
    session_id = client.post("/api/chat/sessions", json={}).json()["id"]
    assert client.post("/api/chat/sessions", json={"mode": "calibration"}).status_code == 422
    whitespace = client.post(f"/api/chat/sessions/{session_id}/messages", json={"content": "   "})
    assert whitespace.status_code == 422
    assert whitespace.json()["error"]["code"] == "validation_failed"
    assert client.get("/api/chat/sessions/9999").status_code == 404
    assert (
        client.post("/api/chat/sessions/9999/messages", json={"content": "Hi"}).status_code == 404
    )
    assert client.get(f"/api/chat/sessions/{session_id}").json()["messages"] == []


def test_chat_provider_failure_persists_no_partial_exchange(settings: Settings) -> None:
    """A provider 503 leaves the newly created session empty for a safe user retry."""
    provider = SequenceProvider([Exception("must not escape")])
    from backend.app.core.errors import ExternalServiceError

    provider.outputs = [ExternalServiceError("The tutor is temporarily unavailable.")]
    upgrade(settings.DATABASE_URL)
    with TestClient(create_app(settings, provider)) as failing_client:
        session_id = failing_client.post("/api/chat/sessions", json={}).json()["id"]
        response = failing_client.post(
            f"/api/chat/sessions/{session_id}/messages", json={"content": "Keep this text"}
        )
        assert response.status_code == 503
        assert response.json()["error"]["message"] == "The tutor is temporarily unavailable."
        detail = failing_client.get(f"/api/chat/sessions/{session_id}").json()
        assert detail["messages"] == []
    assert len(provider.calls) == 1


def test_chat_history_is_capped_across_real_requests(settings: Settings) -> None:
    """Repeated real API exchanges never grow the outbound prompt beyond the configured cap."""
    capped = settings.model_copy(update={"CHAT_HISTORY_MESSAGES": 4})
    provider = SequenceProvider(["First reply", "Second reply", "Third reply"])
    upgrade(capped.DATABASE_URL)
    with TestClient(create_app(capped, provider)) as capped_client:
        session_id = capped_client.post("/api/chat/sessions", json={}).json()["id"]
        for text in ("One", "Two", "Three"):
            response = capped_client.post(
                f"/api/chat/sessions/{session_id}/messages", json={"content": text}
            )
            response.raise_for_status()
        assert len(capped_client.get(f"/api/chat/sessions/{session_id}").json()["messages"]) == 6
    assert len(provider.calls) == 3
    assert len(provider.calls[-1]["messages"]) == 4
    assert provider.calls[-1]["messages"][0]["role"] == "system"
    assert "Three" in provider.calls[-1]["messages"][-1]["content"]


def _add_word(client: TestClient, lemma: str) -> int:
    response = client.post("/api/words", json={"lemma": lemma, "source": "manual"})
    response.raise_for_status()
    return int(response.json()["word"]["id"])


def test_story_auto_selection_returns_marked_found_words_and_deck_data(
    client: TestClient,
) -> None:
    """The deterministic mock produces NLP-validated targets and sufficient picker metadata."""
    cat_id = _add_word(client, "cat")
    phrase_id = _add_word(client, "take off")
    response = client.post("/api/stories", json={"genre": "adventure", "word_count": 2})
    assert response.status_code == 200, response.text
    payload = response.json()
    assert set(payload["found"]) == {"cat", "take off"}
    assert payload["missing"] == []
    assert payload["attempts"] == 1
    assert "**cat**" in payload["story"] and "**take off**" in payload["story"]
    assert [item["id"] for item in payload["words"]] == [cat_id, phrase_id]
    assert all("mastery_weight" in item and "due" in item for item in payload["words"])


def test_story_explicit_ids_preserve_selection_order(client: TestClient) -> None:
    """Explicit owned IDs override automatic count and retain the learner's selection order."""
    first = _add_word(client, "apple")
    second = _add_word(client, "dog")
    response = client.post(
        "/api/stories",
        json={"genre": "everyday", "word_count": 1, "word_ids": [second, first]},
    )
    response.raise_for_status()
    assert [item["id"] for item in response.json()["words"]] == [second, first]


def test_story_requires_learning_words_and_valid_explicit_ids(client: TestClient) -> None:
    """Empty decks and missing/non-learning selections return validation errors, not prose."""
    empty = client.post("/api/stories", json={"genre": "mystery"})
    assert empty.status_code == 422
    word_id = _add_word(client, "known")
    client.put(f"/api/words/{word_id}/status", json={"status": "known"}).raise_for_status()
    rejected = client.post("/api/stories", json={"genre": "mystery", "word_ids": [word_id, 9999]})
    assert rejected.status_code == 422
    assert client.post("/api/stories", json={"genre": "   "}).status_code == 422


def test_story_missing_target_gets_one_correction(settings: Settings) -> None:
    """An omitted target triggers exactly one correction and final matches are recomputed."""
    provider = SequenceProvider(
        [
            '{"story":"A **cat** waited beside the quiet road."}',
            '{"story":"A **cat** and a **dog** shared the quiet road."}',
        ]
    )
    upgrade(settings.DATABASE_URL)
    with TestClient(create_app(settings, provider)) as story_client:
        _add_word(story_client, "cat")
        _add_word(story_client, "dog")
        response = story_client.post("/api/stories", json={"genre": "everyday", "word_count": 2})
        response.raise_for_status()
        payload = response.json()
    assert payload["attempts"] == 2
    assert set(payload["found"]) == {"cat", "dog"}
    assert payload["missing"] == []
    assert len(provider.calls) == 2
    assert "story_correction" in provider.calls[1]["messages"][0]["content"]


def test_story_reports_targets_still_missing_after_correction(settings: Settings) -> None:
    """A failed correction returns the actual second story and an honest missing list."""
    provider = SequenceProvider(
        [
            '{"story":"A **cat** waited."}',
            '{"story":"Only **cat** returned."}',
            '{"story":"unused"}',
        ]
    )
    upgrade(settings.DATABASE_URL)
    with TestClient(create_app(settings, provider)) as story_client:
        _add_word(story_client, "cat")
        _add_word(story_client, "dog")
        payload = story_client.post(
            "/api/stories", json={"genre": "mystery", "word_count": 2}
        ).json()
    assert payload["attempts"] == 2
    assert payload["found"] == ["cat"]
    assert payload["missing"] == ["dog"]
    assert "dog" not in payload["story"]
    assert len(provider.calls) == 2
