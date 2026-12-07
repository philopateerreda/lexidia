"""Integration tests for P4b vector-backed Word Map API, depth bounds, and Cytoscape asset."""

from fastapi.testclient import TestClient

import backend.app.core.database as database
from backend.app.core.config import Settings
from backend.app.core.constants import WORDMAP_MAX_NODES
from backend.app.services.dictionary.storage import (
    DictionaryRecord,
    rebuild_fts,
    write_dictionary_records,
)


def test_p4b_wordmap_combines_sources_respects_bounds_and_hydrates_deck(
    client: TestClient, settings: Settings
) -> None:
    """Word map merges WordNet, co-occurrence, vector neighbors, deck status, and cap bounds."""
    with database.SessionLocal() as session:
        write_dictionary_records(
            session,
            [
                DictionaryRecord(
                    headword=word,
                    definition=f"Definition for {word}",
                    source="unit",
                    zipf_score=5.0,
                )
                for word in ("lantern", "harbor", "compass", "cheerful", "joyful")
            ],
        )
        rebuild_fts(session)
    client.post(
        "/api/words",
        json={
            "lemma": "lantern",
            "context_sentence": "A quiet lantern swung near the wooden harbor dock.",
        },
    )
    depth1 = client.get("/api/wordmap/lantern", params={"depth": 1, "max_nodes": 20})
    assert depth1.status_code == 200
    body = depth1.json()
    assert body["center"] == "lantern"
    assert 1 <= len(body["nodes"]) <= 20
    assert (settings.DATA_DIR / "cache" / "word_vectors.npz").is_file()
    by_id = {node["id"]: node for node in body["nodes"]}
    assert by_id["lantern"]["in_deck"] is True
    assert any(
        edge["type"] == "cooccurrence" and "harbor" in {edge["source"], edge["target"]}
        for edge in body["edges"]
    )

    depth2 = client.get("/api/wordmap/happy", params={"depth": 2})
    assert depth2.status_code == 200
    assert len(depth2.json()["nodes"]) <= WORDMAP_MAX_NODES
    assert client.get("/api/wordmap/happy", params={"depth": 3}).status_code == 422
    assert client.get("/static/vendor/cytoscape.min.js").status_code == 200
