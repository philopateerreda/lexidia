"""Integration tests for P3c image caching, selection, lookup context, and serving."""

from fastapi.testclient import TestClient

import backend.app.core.database as database
from backend.app.core.config import Settings
from backend.app.core.constants import DEFAULT_USER_ID
from backend.app.models.image import WordImage
from backend.app.services.dictionary.storage import (
    DictionaryRecord,
    rebuild_fts,
    write_dictionary_records,
)


def test_p3c_images_cache_prompt_edits_selection_and_lookup_context(
    client: TestClient, settings: Settings
) -> None:
    """Generating, caching, editing prompts, selecting, and serving word images work end to end."""
    with database.SessionLocal() as session:
        write_dictionary_records(
            session,
            [
                DictionaryRecord(
                    headword="lantern",
                    definition="A portable lamp enclosed in a clear protective frame.",
                    source="unit",
                    pos="noun",
                    ipa="/ˈlæntərn/",
                    cefr_level="B1",
                    zipf_score=4.5,
                    example_sentence="She hung a brass lantern by the doorway.",
                )
            ],
        )
        rebuild_fts(session)
    entry_id = client.get("/api/dictionary/lookup", params={"word": "lantern"}).json()[
        "definitions"
    ][0]["id"]
    added = client.post(
        "/api/words",
        json={
            "lemma": "lantern",
            "dictionary_entry_id": entry_id,
            "context_sentence": "The warm lantern guided travelers down the lane.",
        },
    )
    assert added.status_code == 201
    lookup = client.get("/api/dictionary/lookup", params={"word": "lantern"})
    assert lookup.status_code == 200
    assert lookup.json()["context_sentence"] == "The warm lantern guided travelers down the lane."

    initial = client.get("/api/words/lantern/images")
    assert initial.status_code == 200
    body = initial.json()
    assert body["provider"] == "placeholder"
    assert "lantern" in body["default_prompt"]
    assert body["chosen_image_id"] is None
    assert body["items"] == []

    first = client.post("/api/words/lantern/images", json={})
    assert first.status_code == 200
    first_data = first.json()
    assert first_data["cached"] is False
    first_id = first_data["image"]["id"]
    assert first_data["chosen_image_id"] == first_id

    cached_hit = client.post("/api/words/lantern/images", json={"prompt": body["default_prompt"]})
    assert cached_hit.status_code == 200
    assert cached_hit.json()["cached"] is True
    assert cached_hit.json()["image"]["id"] == first_id

    edited = client.post(
        "/api/words/lantern/images",
        json={"prompt": "A brass paper lantern glowing over calm water <test>"},
    )
    assert edited.status_code == 200
    second_data = edited.json()
    assert second_data["cached"] is False
    second_id = second_data["image"]["id"]
    assert second_id != first_id
    assert second_data["chosen_image_id"] == second_id

    served = client.get(second_data["image"]["url"])
    assert served.status_code == 200
    assert served.headers["content-type"].startswith("image/svg+xml")
    assert b"<test>" not in served.content
    assert b"&lt;test&gt;" in served.content

    reselected = client.put(f"/api/words/lantern/images/{first_id}/select")
    assert reselected.status_code == 200
    assert reselected.json()["chosen_image_id"] == first_id
    assert len(reselected.json()["items"]) == 2

    with database.SessionLocal() as session:
        images = session.query(WordImage).filter_by(lemma="lantern").all()
        assert len(images) == 2
        for image in images:
            assert (settings.DATA_DIR / "cache" / "images" / image.filename).is_file()
        assert session.query(WordImage).count() == 2
        assert DEFAULT_USER_ID == 1


def test_p3c_image_select_requires_deck_word_and_matching_lemma(client: TestClient) -> None:
    """Selecting an image fails cleanly when missing, mismatched, or unsaved."""
    client.post("/api/words/harbor/images", json={"prompt": "Calm harbor at sunrise"})
    listing = client.get("/api/words/harbor/images").json()
    img_id = listing["items"][0]["id"]
    unsaved = client.put(f"/api/words/harbor/images/{img_id}/select")
    assert unsaved.status_code == 404
    client.post("/api/words", json={"lemma": "harbor"})
    assert client.put(f"/api/words/lantern/images/{img_id}/select").status_code == 404
    assert client.get("/api/images/999999/file").status_code == 404
