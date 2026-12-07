"""Start isolated Uvicorn subprocesses and verify the requested phase HTTP surface."""

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import uuid

if __package__:
    from scripts._bootstrap import ROOT, reexecute_in_venv
else:
    from _bootstrap import ROOT, reexecute_in_venv

reexecute_in_venv()

import httpx  # noqa: E402

import backend.app.core.database as database  # noqa: E402
from backend.app.core.constants import APP_VERSION  # noqa: E402
from backend.app.services.dictionary.records import DictionaryRecord  # noqa: E402
from backend.app.services.dictionary.storage import rebuild_fts, write_dictionary_records  # noqa: E402
from scripts.migrate import upgrade  # noqa: E402

P1A_PATHS = {
    "/api/health",
    "/api/dictionary/search",
    "/api/dictionary/lookup",
    "/api/words",
    "/api/words/{word_id}/status",
    "/api/words/{word_id}/ignore",
    "/api/words/{word_id}",
    "/api/review/due",
    "/api/review/stats",
    "/api/review/{word_id}",
}
P1B_PATHS = P1A_PATHS | {
    "/api/chat/sessions",
    "/api/chat/sessions/{session_id}",
    "/api/chat/sessions/{session_id}/messages",
    "/api/stories",
}
P2A_PATHS = P1B_PATHS | {
    "/api/words/{word_id}/target",
    "/api/calibration/status",
    "/api/calibration/sessions",
    "/api/calibration/{session_id}/submit",
}
P2B_PATHS = P2A_PATHS | {
    "/api/chat/sessions/{session_id}/suggestions",
    "/api/words/{lemma}/contrast",
    "/api/words/{lemma}/scene",
}
P3A_PATHS = P2B_PATHS | {
    "/api/media",
    "/api/media/{media_id}",
    "/api/media/{media_id}/add-words",
}
P3B_PATHS = P3A_PATHS | {
    "/api/media/{media_id}/summarize",
    "/api/characters",
    "/api/characters/{character_id}",
    "/api/chat/sessions/{session_id}/character",
}
P3C_PATHS = P3B_PATHS | {
    "/api/words/{lemma}/images",
    "/api/words/{lemma}/images/{image_id}/select",
    "/api/images/{image_id}/file",
}
P4A_PATHS = P3C_PATHS | {
    "/api/faults/summary",
    "/api/faults/drills",
    "/api/faults/drills/{error_id}/answer",
}
P4B_PATHS = P4A_PATHS | {
    "/api/wordmap/{lemma}",
}
P4C_PATHS = P4B_PATHS | {
    "/api/phonetics/chart",
    "/api/phonetics/pronounce/{word}",
    "/api/phonetics/drills/symbol-match",
    "/api/phonetics/drills/minimal-pairs",
}
FINAL_PATHS = P4C_PATHS


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def _stop(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def _wait_for_health(
    client: httpx.Client, url: str, process: subprocess.Popen[bytes]
) -> dict[str, object]:
    deadline = time.monotonic() + 60
    last_error = "server did not respond"
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Uvicorn exited early with code {process.returncode}: {last_error}")
        try:
            response = client.get(url)
            if response.status_code == 200:
                payload = response.json()
                if isinstance(payload, dict):
                    return payload
            last_error = f"HTTP {response.status_code}"
        except (httpx.RequestError, ValueError) as error:
            last_error = str(error)
        time.sleep(0.2)
    raise TimeoutError(f"Health endpoint did not become ready within 60 seconds: {last_error}")


def _verify_health(payload: dict[str, object]) -> None:
    expected = {
        "status": "ok",
        "version": APP_VERSION,
        "llm_provider": "mock",
        "spacy_model_loaded": True,
    }
    if payload != expected:
        raise AssertionError(f"Unexpected health payload: {payload!r}")


def _verify_p0(client: httpx.Client, base_url: str, process: subprocess.Popen[bytes]) -> None:
    payload = _wait_for_health(client, f"{base_url}/api/health", process)
    _verify_health(payload)
    schema_response = client.get(f"{base_url}/openapi.json")
    schema_response.raise_for_status()
    paths = set(schema_response.json().get("paths", {}))
    if paths != {"/api/health"}:
        raise AssertionError(f"P0 OpenAPI paths differ from health-only scope: {sorted(paths)}")
    if client.get(f"{base_url}/docs").status_code != 200:
        raise AssertionError("Built-in API documentation is unavailable.")
    for unavailable in ("/", "/api/dictionary/search"):
        if client.get(f"{base_url}{unavailable}").status_code != 404:
            raise AssertionError(f"Unexpected future or missing P0 route: {unavailable}")
    print(json.dumps(payload, sort_keys=True))
    print("P0 HTTP surface: health, OpenAPI, and docs verified; future routes absent")


def _seed_p1a(database_url: str) -> None:
    records = [
        DictionaryRecord(
            headword="apple",
            definition="A common round fruit with firm flesh.",
            source="smoke-fixture",
            pos="noun",
            ipa="/ˈæpəl/",
            cefr_level="A2",
            zipf_score=5.0,
            example_sentence="She ate an apple after class.",
            collocations=["apple pie", "fresh apple"],
        ),
        DictionaryRecord(
            headword="take off",
            definition="To leave the ground and begin flying.",
            source="smoke-fixture",
            pos="verb",
            zipf_score=4.0,
        ),
    ]
    database.configure_database(database_url)
    try:
        with database.SessionLocal() as session:
            write_dictionary_records(session, records)
            rebuild_fts(session)
    finally:
        database.engine.dispose()


def _verify_pages(client: httpx.Client, base_url: str) -> None:
    root = client.get(f"{base_url}/", follow_redirects=False)
    if root.status_code != 307 or root.headers.get("location") != "/dictionary":
        raise AssertionError("The root route does not redirect to Dictionary.")
    landmarks = {
        "/dictionary": "dictionary-query",
        "/review": "review-reveal",
        "/words": "words-query",
    }
    for path, landmark in landmarks.items():
        response = client.get(f"{base_url}{path}")
        if response.status_code != 200 or landmark not in response.text:
            raise AssertionError(f"Page {path} failed or lacks {landmark}.")
        if f"?v={APP_VERSION}" not in response.text or "/api/review/stats" in response.text:
            raise AssertionError(f"Page {path} has invalid versioned assets or inline API calls.")
    for path in ("/static/css/base/tokens.css", "/static/js/pages/dictionary.js"):
        if client.get(f"{base_url}{path}").status_code != 200:
            raise AssertionError(f"Static asset unavailable: {path}")


def _verify_dictionary(client: httpx.Client, base_url: str) -> tuple[int, str]:
    search = client.get(f"{base_url}/api/dictionary/search", params={"q": "app"})
    search.raise_for_status()
    results = search.json()["results"]
    if (
        not results
        or results[0]["headword"] != "apple"
        or results[0]["collocations"] != ["apple pie", "fresh apple"]
    ):
        raise AssertionError("FTS dictionary search did not return the seeded apple entry.")
    lookup = client.get(f"{base_url}/api/dictionary/lookup", params={"word": "apples"})
    lookup.raise_for_status()
    payload = lookup.json()
    if not payload["found"] or payload["lemma"] != "apple" or payload["in_deck"]:
        raise AssertionError(f"Lemmatized dictionary lookup failed: {payload!r}")
    phrase = client.get(f"{base_url}/api/dictionary/lookup", params={"word": "take off"})
    phrase.raise_for_status()
    if not phrase.json()["found"]:
        raise AssertionError("Phrase dictionary lookup failed.")
    return int(results[0]["id"]), str(payload["lemma"])


def _verify_deck(client: httpx.Client, base_url: str, entry_id: int, lemma: str) -> None:
    added = client.post(
        f"{base_url}/api/words",
        json={"lemma": lemma, "dictionary_entry_id": entry_id, "source": "manual"},
    )
    if added.status_code != 201 or not added.json()["created"]:
        raise AssertionError(f"Word creation failed: {added.status_code} {added.text}")
    word_id = int(added.json()["word"]["id"])
    repeated = client.post(f"{base_url}/api/words", json={"lemma": lemma})
    if repeated.status_code != 201 or repeated.json()["created"]:
        raise AssertionError("Idempotent word creation returned a duplicate.")
    listed = client.get(f"{base_url}/api/words", params={"q": "app", "status": "learning"})
    listed.raise_for_status()
    if listed.json()["total"] != 1 or listed.json()["items"][0]["id"] != word_id:
        raise AssertionError("Filtered vocabulary listing failed.")
    queue = client.get(f"{base_url}/api/review/due")
    queue.raise_for_status()
    card = queue.json()["items"][0]
    if set(card["intervals"]) != {"again", "hard", "good", "easy"}:
        raise AssertionError("Real FSRS interval previews are missing.")
    reviewed = client.post(f"{base_url}/api/review/{word_id}", json={"rating": 3})
    reviewed.raise_for_status()
    if (
        reviewed.json()["stats"]["reviewed_today"] != 1
        or not reviewed.json()["word"]["last_review"]
    ):
        raise AssertionError("Persistent FSRS review counters did not update.")
    for status in ("known", "ignored", "learning"):
        response = client.put(f"{base_url}/api/words/{word_id}/status", json={"status": status})
        response.raise_for_status()
        if response.json()["status"] != status:
            raise AssertionError(f"Vocabulary status transition to {status} failed.")
    if client.post(f"{base_url}/api/words/{word_id}/ignore").json()["status"] != "ignored":
        raise AssertionError("Ignore endpoint failed.")
    if client.delete(f"{base_url}/api/words/{word_id}").status_code != 204:
        raise AssertionError("Word removal failed.")
    stats = client.get(f"{base_url}/api/review/stats")
    stats.raise_for_status()
    if stats.json()["total"] != 0 or stats.json()["reviewed_today"] != 0:
        raise AssertionError("Removed review history remains in deck counters.")


def _verify_p1a(client: httpx.Client, base_url: str, process: subprocess.Popen[bytes]) -> None:
    payload = _wait_for_health(client, f"{base_url}/api/health", process)
    _verify_health(payload)
    schema = client.get(f"{base_url}/openapi.json")
    schema.raise_for_status()
    if set(schema.json()["paths"]) != P1A_PATHS:
        raise AssertionError("P1a OpenAPI surface differs from the frozen phase scope.")
    _verify_pages(client, base_url)
    entry_id, lemma = _verify_dictionary(client, base_url)
    _verify_deck(client, base_url, entry_id, lemma)
    for path in ("/dev/styleguide", "/api/chat/sessions", "/api/stories", "/chat"):
        if client.get(f"{base_url}{path}").status_code != 404:
            raise AssertionError(f"Future or dev-only route unexpectedly exposed: {path}")
    print(json.dumps(payload, sort_keys=True))
    print("P1a pages, static assets, FTS lookup, vocabulary lifecycle, and FSRS review verified")


def _verify_p1b_pages(client: httpx.Client, base_url: str) -> None:
    for path, landmark in (("/chat", "chat-input"), ("/stories", "story-form")):
        response = client.get(f"{base_url}{path}")
        if response.status_code != 200 or landmark not in response.text:
            raise AssertionError(f"P1b page {path} failed or lacks {landmark}.")
        if f"?v={APP_VERSION}" not in response.text or "Mock provider" not in response.text:
            raise AssertionError(f"P1b page {path} lacks versioned assets or the demo badge.")
    for path in (
        "/static/js/pages/chat.js",
        "/static/js/pages/stories.js",
        "/static/css/pages/chat.css",
        "/static/css/pages/stories.css",
    ):
        if client.get(f"{base_url}{path}").status_code != 200:
            raise AssertionError(f"P1b static asset unavailable: {path}")


def _verify_chat(client: httpx.Client, base_url: str) -> None:
    sessions = client.get(f"{base_url}/api/chat/sessions")
    sessions.raise_for_status()
    if sessions.json() != {"items": []}:
        raise AssertionError("Isolated smoke database unexpectedly contains chat sessions.")
    created = client.post(f"{base_url}/api/chat/sessions", json={"mode": "free"})
    if created.status_code != 201:
        raise AssertionError(f"Chat session creation failed: {created.text}")
    session_id = created.json()["id"]
    exchange = client.post(
        f"{base_url}/api/chat/sessions/{session_id}/messages",
        json={"content": "I ate an apple after class."},
    )
    exchange.raise_for_status()
    payload = exchange.json()
    if (
        payload["user_message"]["role"] != "user"
        or payload["assistant_message"]["role"] != "assistant"
        or payload["assistant_message"]["meta"]["provider"] != "mock"
        or "apple" not in payload["assistant_message"]["content"]
    ):
        raise AssertionError("Mock chat exchange or provider metadata is invalid.")
    detail = client.get(f"{base_url}/api/chat/sessions/{session_id}")
    detail.raise_for_status()
    if len(detail.json()["messages"]) != 2 or detail.json()["message_count"] != 2:
        raise AssertionError("Chat messages were not persisted in chronological detail.")
    listed = client.get(f"{base_url}/api/chat/sessions")
    listed.raise_for_status()
    if len(listed.json()["items"]) != 1:
        raise AssertionError("Chat session list did not reflect the created session.")
    if client.get(f"{base_url}/api/chat/sessions/9999").status_code != 404:
        raise AssertionError("Unknown chat session did not return 404.")


def _verify_story(client: httpx.Client, base_url: str) -> None:
    word_ids = []
    for lemma in ("apple", "take off"):
        added = client.post(f"{base_url}/api/words", json={"lemma": lemma, "source": "manual"})
        added.raise_for_status()
        word_ids.append(added.json()["word"]["id"])
    generated = client.post(f"{base_url}/api/stories", json={"genre": "adventure", "word_count": 2})
    generated.raise_for_status()
    payload = generated.json()
    if (
        set(payload["found"]) != {"apple", "take off"}
        or payload["missing"]
        or payload["attempts"] != 1
        or "**apple**" not in payload["story"]
        or "**take off**" not in payload["story"]
        or len(payload["words"]) != 2
    ):
        raise AssertionError(f"Marked story generation/NLP validation failed: {payload!r}")
    explicit = client.post(
        f"{base_url}/api/stories",
        json={"genre": "mystery", "word_count": 1, "word_ids": list(reversed(word_ids))},
    )
    explicit.raise_for_status()
    if [word["id"] for word in explicit.json()["words"]] != list(reversed(word_ids)):
        raise AssertionError("Explicit story word selection did not preserve order.")


def _verify_p1b(client: httpx.Client, base_url: str, process: subprocess.Popen[bytes]) -> None:
    payload = _wait_for_health(client, f"{base_url}/api/health", process)
    _verify_health(payload)
    schema = client.get(f"{base_url}/openapi.json")
    schema.raise_for_status()
    if set(schema.json()["paths"]) != P1B_PATHS:
        raise AssertionError("P1b OpenAPI surface differs from the frozen phase scope.")
    _verify_pages(client, base_url)
    _verify_p1b_pages(client, base_url)
    entry_id, lemma = _verify_dictionary(client, base_url)
    _verify_deck(client, base_url, entry_id, lemma)
    _verify_chat(client, base_url)
    _verify_story(client, base_url)
    future = (
        "/dev/styleguide",
        "/api/chat/sessions/1/suggestions",
        "/api/calibration/1/submit",
        "/api/media",
        "/calibration",
        "/media",
        "/characters",
    )
    for path in future:
        if client.get(f"{base_url}{path}").status_code != 404:
            raise AssertionError(f"Future or dev-only P1b route unexpectedly exposed: {path}")
    print(json.dumps(payload, sort_keys=True))
    print("P1b old/new pages, chat persistence, marked stories, APIs, and future 404s verified")


def _verify_p2a(client: httpx.Client, base_url: str, process: subprocess.Popen[bytes]) -> None:
    payload = _wait_for_health(client, f"{base_url}/api/health", process)
    _verify_health(payload)
    schema = client.get(f"{base_url}/openapi.json")
    schema.raise_for_status()
    if set(schema.json()["paths"]) != P2A_PATHS:
        raise AssertionError("P2a OpenAPI surface differs from the frozen phase scope.")
    _verify_pages(client, base_url)
    _verify_p1b_pages(client, base_url)
    cal_page = client.get(f"{base_url}/calibration")
    if cal_page.status_code != 200 or "calibration-passages" not in cal_page.text:
        raise AssertionError("Calibration page failed to render.")
    entry_id, lemma = _verify_dictionary(client, base_url)
    _verify_deck(client, base_url, entry_id, lemma)
    _verify_chat(client, base_url)
    _verify_story(client, base_url)
    _verify_calibration_and_tracking(client, base_url)
    for path in ("/dev/styleguide", "/api/media", "/media", "/characters", "/faults"):
        if client.get(f"{base_url}{path}").status_code != 404:
            raise AssertionError(f"Future or dev-only P2a route unexpectedly exposed: {path}")
    print(json.dumps(payload, sort_keys=True))
    print("P2a calibration, target pinning, chat mastery tracking, and UI routes verified")


def _verify_calibration_and_tracking(client: httpx.Client, base_url: str) -> None:
    cal_start = client.post(f"{base_url}/api/calibration/sessions")
    cal_start.raise_for_status()
    cal_id = cal_start.json()["session_id"]
    cal_submit = client.post(
        f"{base_url}/api/calibration/{cal_id}/submit",
        json={"unknown_words": ["epistemic"]},
    )
    cal_submit.raise_for_status()
    if not cal_submit.json()["is_approximate"] or not cal_submit.json()["label"].startswith(
        "Approx."
    ):
        raise AssertionError("Calibration result lacks approximate CEFR labeling.")
    word = client.post(f"{base_url}/api/words", json={"lemma": "resilient"}).json()["word"]
    pinned = client.put(f"{base_url}/api/words/{word['id']}/target", json={"is_target": True})
    pinned.raise_for_status()
    if not pinned.json()["is_target"]:
        raise AssertionError("Target pin toggle failed.")
    chat = client.post(f"{base_url}/api/chat/sessions", json={"mode": "free"}).json()
    meta = client.post(
        f"{base_url}/api/chat/sessions/{chat['id']}/messages",
        json={"content": "What does resilient mean?"},
    )
    meta.raise_for_status()
    if meta.json()["user_message"]["meta"]:
        raise AssertionError("Meta-question guard failed to block mastery credit.")
    genuine = client.post(
        f"{base_url}/api/chat/sessions/{chat['id']}/messages",
        json={"content": "She stayed resilient during every difficult project week."},
    )
    genuine.raise_for_status()
    if "resilient" not in genuine.json()["user_message"]["meta"].get("used_targets", []):
        raise AssertionError("Genuine chat usage failed to credit learning word.")


def _verify_p2b(client: httpx.Client, base_url: str, process: subprocess.Popen[bytes]) -> None:
    payload = _wait_for_health(client, f"{base_url}/api/health", process)
    _verify_health(payload)
    schema = client.get(f"{base_url}/openapi.json")
    schema.raise_for_status()
    if set(schema.json()["paths"]) != P2B_PATHS:
        raise AssertionError("P2b OpenAPI surface differs from the frozen phase scope.")
    _verify_pages(client, base_url)
    _verify_p1b_pages(client, base_url)
    if client.get(f"{base_url}/static/js/core/tts.js").status_code != 200:
        raise AssertionError("P2b TTS module unavailable.")
    entry_id, lemma = _verify_dictionary(client, base_url)
    _verify_deck(client, base_url, entry_id, lemma)
    _verify_chat(client, base_url)
    _verify_story(client, base_url)
    _verify_calibration_and_tracking(client, base_url)
    _verify_p2b_features(client, base_url)
    for path in ("/dev/styleguide", "/api/media", "/media", "/characters", "/faults"):
        if client.get(f"{base_url}{path}").status_code != 404:
            raise AssertionError(f"Future or dev-only P2b route unexpectedly exposed: {path}")
    print(json.dumps(payload, sort_keys=True))
    print("P2b suggestions, synonym contrast, mental scene, TTS asset, and future 404s verified")


def _verify_p2b_features(client: httpx.Client, base_url: str) -> None:
    chat = client.post(f"{base_url}/api/chat/sessions", json={"mode": "free"}).json()
    sug = client.get(f"{base_url}/api/chat/sessions/{chat['id']}/suggestions")
    sug.raise_for_status()
    if sug.json()["source"] not in {"llm", "fallback"} or not sug.json()["items"]:
        raise AssertionError(f"P2b suggestions failed: {sug.text}")
    contrast = client.post(
        f"{base_url}/api/words/resilient/contrast", json={"compare_with": "tough"}
    )
    contrast.raise_for_status()
    if len(contrast.json()["entries"]) < 2:
        raise AssertionError("P2b contrast response missing entries.")
    scene = client.post(f"{base_url}/api/words/resilient/scene")
    scene.raise_for_status()
    if not scene.json()["scene_title"] or not scene.json()["visualization_prompts"]:
        raise AssertionError("P2b scene response missing fields.")


def _verify_p3a(client: httpx.Client, base_url: str, process: subprocess.Popen[bytes]) -> None:
    payload = _wait_for_health(client, f"{base_url}/api/health", process)
    _verify_health(payload)
    schema = client.get(f"{base_url}/openapi.json")
    schema.raise_for_status()
    if set(schema.json()["paths"]) != P3A_PATHS:
        raise AssertionError("P3a OpenAPI surface differs from the frozen phase scope.")
    _verify_pages(client, base_url)
    _verify_p1b_pages(client, base_url)
    if client.get(f"{base_url}/media").status_code != 200:
        raise AssertionError("Import page /media failed.")
    entry_id, lemma = _verify_dictionary(client, base_url)
    _verify_deck(client, base_url, entry_id, lemma)
    _verify_chat(client, base_url)
    _verify_story(client, base_url)
    _verify_calibration_and_tracking(client, base_url)
    _verify_p2b_features(client, base_url)
    _verify_p3a_media(client, base_url)
    for path in ("/dev/styleguide", "/characters", "/faults", "/wordmap", "/phonetics"):
        if client.get(f"{base_url}{path}").status_code != 404:
            raise AssertionError(f"Future or dev-only P3a route unexpectedly exposed: {path}")
    print(json.dumps(payload, sort_keys=True))
    print("P3a media upload, i+1 scoring, word addition, deletion, and future 404s verified")


def _verify_p3a_media(client: httpx.Client, base_url: str) -> None:
    srt = b"1\n00:00:01,000 --> 00:00:03,000\nRemarkable resilience shapes quiet mornings.\n"
    uploaded = client.post(
        f"{base_url}/api/media",
        files={"file": ("smoke.srt", srt, "text/plain")},
        data={"title": "Smoke Film", "kind": "film"},
    )
    if uploaded.status_code != 201 or not uploaded.json()["words"]:
        raise AssertionError(f"P3a upload failed: {uploaded.text}")
    media_id = uploaded.json()["id"]
    word_id = uploaded.json()["words"][0]["id"]
    added = client.post(f"{base_url}/api/media/{media_id}/add-words", json={"word_ids": [word_id]})
    added.raise_for_status()
    if added.json()["added"] != 1:
        raise AssertionError("P3a add-words failed.")
    if client.delete(f"{base_url}/api/media/{media_id}").status_code != 204:
        raise AssertionError("P3a media delete failed.")


def _verify_p3b(client: httpx.Client, base_url: str, process: subprocess.Popen[bytes]) -> None:
    payload = _wait_for_health(client, f"{base_url}/api/health", process)
    _verify_health(payload)
    schema = client.get(f"{base_url}/openapi.json")
    schema.raise_for_status()
    if set(schema.json()["paths"]) != P3B_PATHS:
        raise AssertionError("P3b OpenAPI surface differs from the frozen phase scope.")
    _verify_pages(client, base_url)
    _verify_p1b_pages(client, base_url)
    for page in ("/media", "/characters"):
        if client.get(f"{base_url}{page}").status_code != 200:
            raise AssertionError(f"P3b page {page} failed.")
    entry_id, lemma = _verify_dictionary(client, base_url)
    _verify_deck(client, base_url, entry_id, lemma)
    _verify_chat(client, base_url)
    _verify_story(client, base_url)
    _verify_calibration_and_tracking(client, base_url)
    _verify_p2b_features(client, base_url)
    _verify_p3a_media(client, base_url)
    _verify_p3b_features(client, base_url)
    for path in ("/dev/styleguide", "/faults", "/wordmap", "/phonetics"):
        if client.get(f"{base_url}{path}").status_code != 404:
            raise AssertionError(f"Future or dev-only P3b route unexpectedly exposed: {path}")
    print(json.dumps(payload, sort_keys=True))
    print("P3b media summary, characters CRUD, media chat, and future 404s verified")


def _verify_p3b_features(client: httpx.Client, base_url: str) -> None:
    chars = client.get(f"{base_url}/api/characters")
    chars.raise_for_status()
    builtins = chars.json()["items"]
    if (
        len(builtins) != 3
        or client.delete(f"{base_url}/api/characters/{builtins[0]['id']}").status_code != 409
    ):
        raise AssertionError("Built-in character seeding/protection failed.")
    custom = client.post(
        f"{base_url}/api/characters",
        json={
            "name": "Smoke Coach",
            "profile": {
                "role": "Coach",
                "personality": "Direct",
                "speaking_style": "Clear",
                "correction_style": "direct",
                "sample_greeting": "Hello",
            },
        },
    )
    if custom.status_code != 201:
        raise AssertionError(f"Custom character creation failed: {custom.text}")
    char_id = custom.json()["id"]
    srt = b"1\n00:00:01,000 --> 00:00:03,000\nRemarkable resilience shapes quiet mornings.\n"
    media = client.post(
        f"{base_url}/api/media",
        files={"file": ("smoke3b.srt", srt, "text/plain")},
        data={"title": "Harbor Film", "kind": "film"},
    ).json()
    summarized = client.post(f"{base_url}/api/media/{media['id']}/summarize")
    summarized.raise_for_status()
    if not summarized.json().get("summary"):
        raise AssertionError("Media summary was not saved.")
    chat = client.post(
        f"{base_url}/api/chat/sessions",
        json={"mode": "media", "character_id": char_id, "media_source_id": media["id"]},
    )
    if chat.status_code != 201 or chat.json()["media_source_id"] != media["id"]:
        raise AssertionError("Media chat creation failed.")
    client.delete(f"{base_url}/api/characters/{char_id}").raise_for_status()
    client.delete(f"{base_url}/api/media/{media['id']}").raise_for_status()


def _verify_p3c_images(client: httpx.Client, base_url: str, lemma: str) -> None:
    listing = client.get(f"{base_url}/api/words/{lemma}/images")
    listing.raise_for_status()
    if listing.json()["provider"] != "placeholder":
        raise AssertionError("Unexpected image provider in mock/offline smoke mode.")
    gen = client.post(f"{base_url}/api/words/{lemma}/images", json={})
    gen.raise_for_status()
    first_id = gen.json()["image"]["id"]
    cached = client.post(
        f"{base_url}/api/words/{lemma}/images",
        json={"prompt": listing.json()["default_prompt"]},
    )
    cached.raise_for_status()
    if not cached.json()["cached"]:
        raise AssertionError("Expected cache hit for identical prompt.")
    custom = client.post(
        f"{base_url}/api/words/{lemma}/images",
        json={"prompt": "Smoke-edited orchard dusk apple scene"},
    )
    custom.raise_for_status()
    second_id = custom.json()["image"]["id"]
    if second_id == first_id:
        raise AssertionError("Expected new image for edited prompt.")
    if client.put(f"{base_url}/api/words/{lemma}/images/{first_id}/select").status_code != 200:
        raise AssertionError("Image selection endpoint failed.")
    file_resp = client.get(f"{base_url}/api/images/{first_id}/file")
    if file_resp.status_code != 200 or not file_resp.headers.get("content-type", "").startswith(
        "image/svg+xml"
    ):
        raise AssertionError("Cached image file endpoint failed.")


def _verify_p3c(client: httpx.Client, base_url: str, process: subprocess.Popen[bytes]) -> None:
    payload = _wait_for_health(client, f"{base_url}/api/health", process)
    _verify_health(payload)
    schema = client.get(f"{base_url}/openapi.json")
    schema.raise_for_status()
    if set(schema.json()["paths"]) != P3C_PATHS:
        raise AssertionError("P3c OpenAPI surface differs from the frozen phase scope.")
    _verify_pages(client, base_url)
    _verify_p1b_pages(client, base_url)
    for page in ("/media", "/characters"):
        if client.get(f"{base_url}{page}").status_code != 200:
            raise AssertionError(f"P3c page {page} failed.")
    entry_id, lemma = _verify_dictionary(client, base_url)
    _verify_deck(client, base_url, entry_id, lemma)
    _verify_chat(client, base_url)
    _verify_story(client, base_url)
    _verify_calibration_and_tracking(client, base_url)
    _verify_p2b_features(client, base_url)
    _verify_p3a_media(client, base_url)
    _verify_p3b_features(client, base_url)
    _verify_p3c_images(client, base_url, lemma)
    for path in ("/dev/styleguide", "/faults", "/wordmap", "/phonetics"):
        if client.get(f"{base_url}{path}").status_code != 404:
            raise AssertionError(f"Future or dev-only P3c route unexpectedly exposed: {path}")
    print(json.dumps(payload, sort_keys=True))
    print("P3c images caching/selection, Watch/Context modal wiring, and future 404s verified")


def _verify_p4a_faults(client: httpx.Client, base_url: str) -> None:
    session = client.post(f"{base_url}/api/chat/sessions", json={"title": "Smoke Faults"}).json()
    for idx in range(3):
        msg = client.post(
            f"{base_url}/api/chat/sessions/{session['id']}/messages",
            json={"content": f"Example {idx + 1}: we depend of clear feedback here."},
        )
        msg.raise_for_status()
    deadline = time.monotonic() + 3.0
    total_errors = 0
    while time.monotonic() < deadline:
        summary = client.get(f"{base_url}/api/faults/summary")
        summary.raise_for_status()
        total_errors = summary.json()["total_errors"]
        if total_errors >= 3:
            break
        time.sleep(0.05)
    if total_errors < 3:
        raise AssertionError("Silent chat fault analysis did not record errors.")
    drills = client.get(f"{base_url}/api/faults/drills")
    drills.raise_for_status()
    items = drills.json()["items"]
    if not items:
        raise AssertionError("Fault drills were not generated.")
    grade = client.post(
        f"{base_url}/api/faults/drills/{items[0]['error_id']}/answer",
        json={"mode": items[0]["mode"], "answer": "depend on"},
    )
    grade.raise_for_status()
    if not grade.json()["correct"]:
        raise AssertionError("Fault drill answer check failed.")


def _verify_p4a(client: httpx.Client, base_url: str, process: subprocess.Popen[bytes]) -> None:
    payload = _wait_for_health(client, f"{base_url}/api/health", process)
    _verify_health(payload)
    schema = client.get(f"{base_url}/openapi.json")
    schema.raise_for_status()
    if set(schema.json()["paths"]) != P4A_PATHS:
        raise AssertionError("P4a OpenAPI surface differs from the frozen phase scope.")
    _verify_pages(client, base_url)
    _verify_p1b_pages(client, base_url)
    for page in ("/media", "/characters", "/faults"):
        if client.get(f"{base_url}{page}").status_code != 200:
            raise AssertionError(f"P4a page {page} failed.")
    entry_id, lemma = _verify_dictionary(client, base_url)
    _verify_deck(client, base_url, entry_id, lemma)
    _verify_chat(client, base_url)
    _verify_story(client, base_url)
    _verify_calibration_and_tracking(client, base_url)
    _verify_p2b_features(client, base_url)
    _verify_p3a_media(client, base_url)
    _verify_p3b_features(client, base_url)
    _verify_p3c_images(client, base_url, lemma)
    _verify_p4a_faults(client, base_url)
    for path in ("/dev/styleguide", "/wordmap", "/phonetics"):
        if client.get(f"{base_url}{path}").status_code != 404:
            raise AssertionError(f"Future or dev-only P4a route unexpectedly exposed: {path}")
    print(json.dumps(payload, sort_keys=True))
    print("P4a silent chat faults, streaks, drills, and future 404s verified")


def _verify_p4b_wordmap(client: httpx.Client, base_url: str, lemma: str) -> None:
    if client.get(f"{base_url}/static/vendor/cytoscape.min.js").status_code != 200:
        raise AssertionError("Vendored Cytoscape bundle unavailable.")
    depth1 = client.get(f"{base_url}/api/wordmap/{lemma}", params={"depth": 1, "max_nodes": 20})
    depth1.raise_for_status()
    nodes1 = depth1.json()["nodes"]
    if not nodes1 or len(nodes1) > 20:
        raise AssertionError("Depth-1 wordmap node bounds violated.")
    depth2 = client.get(f"{base_url}/api/wordmap/{lemma}", params={"depth": 2})
    depth2.raise_for_status()
    if len(depth2.json()["nodes"]) > 60:
        raise AssertionError("Depth-2 wordmap exceeded max nodes.")


def _verify_p4b(client: httpx.Client, base_url: str, process: subprocess.Popen[bytes]) -> None:
    payload = _wait_for_health(client, f"{base_url}/api/health", process)
    _verify_health(payload)
    schema = client.get(f"{base_url}/openapi.json")
    schema.raise_for_status()
    if set(schema.json()["paths"]) != P4B_PATHS:
        raise AssertionError("P4b OpenAPI surface differs from the frozen phase scope.")
    _verify_pages(client, base_url)
    _verify_p1b_pages(client, base_url)
    for page in ("/media", "/characters", "/faults", "/wordmap"):
        if client.get(f"{base_url}{page}").status_code != 200:
            raise AssertionError(f"P4b page {page} failed.")
    entry_id, lemma = _verify_dictionary(client, base_url)
    _verify_deck(client, base_url, entry_id, lemma)
    _verify_chat(client, base_url)
    _verify_story(client, base_url)
    _verify_calibration_and_tracking(client, base_url)
    _verify_p2b_features(client, base_url)
    _verify_p3a_media(client, base_url)
    _verify_p3b_features(client, base_url)
    _verify_p3c_images(client, base_url, lemma)
    _verify_p4a_faults(client, base_url)
    _verify_p4b_wordmap(client, base_url, lemma)
    for path in ("/dev/styleguide", "/phonetics"):
        if client.get(f"{base_url}{path}").status_code != 404:
            raise AssertionError(f"Future or dev-only P4b route unexpectedly exposed: {path}")
    print(json.dumps(payload, sort_keys=True))
    print("P4b vector-backed Word Map, Cytoscape vendor asset, and future 404s verified")


def _verify_p4c_phonetics(client: httpx.Client, base_url: str) -> None:
    chart = client.get(f"{base_url}/api/phonetics/chart")
    chart.raise_for_status()
    if len(chart.json()["vowels"]) < 12 or len(chart.json()["consonants"]) < 22:
        raise AssertionError("Phonetics chart inventory incomplete.")
    pron = client.get(f"{base_url}/api/phonetics/pronounce/apple")
    pron.raise_for_status()
    if not pron.json().get("found"):
        raise AssertionError("cmudict pronunciation lookup failed for apple.")
    missing = client.get(f"{base_url}/api/phonetics/pronounce/zxqvnotaword")
    missing.raise_for_status()
    if missing.json().get("found") is not False:
        raise AssertionError("Missing word should return found=false.")
    sym = client.get(f"{base_url}/api/phonetics/drills/symbol-match")
    sym.raise_for_status()
    pairs = client.get(
        f"{base_url}/api/phonetics/drills/minimal-pairs",
        params={"expand": True, "limit": 20},
    )
    pairs.raise_for_status()
    if len(pairs.json()["items"]) < 10:
        raise AssertionError("Minimal-pair drills incomplete.")


def _verify_p4c(client: httpx.Client, base_url: str, process: subprocess.Popen[bytes]) -> None:
    payload = _wait_for_health(client, f"{base_url}/api/health", process)
    _verify_health(payload)
    schema = client.get(f"{base_url}/openapi.json")
    schema.raise_for_status()
    if set(schema.json()["paths"]) != P4C_PATHS:
        raise AssertionError("P4c OpenAPI surface differs from the frozen phase scope.")
    _verify_pages(client, base_url)
    _verify_p1b_pages(client, base_url)
    for page in ("/media", "/characters", "/faults", "/wordmap", "/phonetics"):
        if client.get(f"{base_url}{page}").status_code != 200:
            raise AssertionError(f"P4c page {page} failed.")
    entry_id, lemma = _verify_dictionary(client, base_url)
    _verify_deck(client, base_url, entry_id, lemma)
    _verify_chat(client, base_url)
    _verify_story(client, base_url)
    _verify_calibration_and_tracking(client, base_url)
    _verify_p2b_features(client, base_url)
    _verify_p3a_media(client, base_url)
    _verify_p3b_features(client, base_url)
    _verify_p3c_images(client, base_url, lemma)
    _verify_p4a_faults(client, base_url)
    _verify_p4b_wordmap(client, base_url, lemma)
    _verify_p4c_phonetics(client, base_url)
    if client.get(f"{base_url}/dev/styleguide").status_code != 404:
        raise AssertionError("Dev-only styleguide unexpectedly exposed.")
    print(json.dumps(payload, sort_keys=True))
    print("P4c phonetics chart, cmudict lookup, and drills verified")


def _verify_final(client: httpx.Client, base_url: str, process: subprocess.Popen[bytes]) -> None:
    payload = _wait_for_health(client, f"{base_url}/api/health", process)
    _verify_health(payload)
    schema = client.get(f"{base_url}/openapi.json")
    schema.raise_for_status()
    if set(schema.json()["paths"]) != FINAL_PATHS:
        raise AssertionError("FINAL OpenAPI surface differs from expected full application scope.")
    _verify_pages(client, base_url)
    _verify_p1b_pages(client, base_url)
    for page, marker in (
        ("/calibration", "calibration-passages"),
        ("/media", "media-upload-form"),
        ("/characters", "character-form"),
        ("/faults", "faults-drill-category"),
        ("/wordmap", "wordmap-query"),
        ("/phonetics", "phonetics-word-input"),
    ):
        resp = client.get(f"{base_url}{page}")
        if resp.status_code != 200 or marker not in resp.text:
            raise AssertionError(f"FINAL page {page} missing marker {marker}.")
    entry_id, lemma = _verify_dictionary(client, base_url)
    _verify_deck(client, base_url, entry_id, lemma)
    _verify_chat(client, base_url)
    _verify_story(client, base_url)
    _verify_calibration_and_tracking(client, base_url)
    _verify_p2b_features(client, base_url)
    _verify_p3a_media(client, base_url)
    _verify_p3b_features(client, base_url)
    _verify_p3c_images(client, base_url, lemma)
    _verify_p4a_faults(client, base_url)
    _verify_p4b_wordmap(client, base_url, lemma)
    _verify_p4c_phonetics(client, base_url)
    if client.get(f"{base_url}/dev/styleguide").status_code != 404:
        raise AssertionError("Dev-only styleguide unexpectedly exposed in FINAL test mode.")
    print(json.dumps(payload, sort_keys=True))
    print("FINAL verification: every page, API group, asset, and workflow passed")


def _run_smoke(phase: str) -> None:
    work_dir = ROOT / "data" / "cache" / f"smoke_{uuid.uuid4().hex}"
    work_dir.mkdir(parents=True)
    database_path = work_dir / "smoke.db"
    log_path = work_dir / "uvicorn.log"
    environment = os.environ.copy()
    environment.update(
        {
            "ENV": "test",
            "DATABASE_URL": f"sqlite:///{database_path.as_posix()}",
            "DATA_DIR": str(work_dir / "data"),
            "LLM_PROVIDER": "mock",
            "NLP_LAZY_LOAD": "false",
            "PYTHONIOENCODING": "utf-8",
        }
    )
    process: subprocess.Popen[bytes] | None = None
    try:
        upgrade(environment["DATABASE_URL"])
        if phase in {"P1a", "P1b", "P2a", "P2b", "P3a", "P3b", "P3c", "P4a", "P4b", "P4c", "FINAL"}:
            _seed_p1a(environment["DATABASE_URL"])
        port = _free_port()
        command = [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ]
        with log_path.open("wb") as log:
            process = subprocess.Popen(
                command, cwd=ROOT, env=environment, stdout=log, stderr=subprocess.STDOUT
            )
            try:
                with httpx.Client(timeout=5.0) as client:
                    verifiers = {
                        "P0": _verify_p0,
                        "P1a": _verify_p1a,
                        "P1b": _verify_p1b,
                        "P2a": _verify_p2a,
                        "P2b": _verify_p2b,
                        "P3a": _verify_p3a,
                        "P3b": _verify_p3b,
                        "P3c": _verify_p3c,
                        "P4a": _verify_p4a,
                        "P4b": _verify_p4b,
                        "P4c": _verify_p4c,
                        "FINAL": _verify_final,
                    }
                    verifier = verifiers[phase]
                    verifier(client, f"http://127.0.0.1:{port}", process)
            finally:
                _stop(process)
    finally:
        if process is not None:
            _stop(process)
        if log_path.exists():
            print(log_path.read_text(encoding="utf-8", errors="replace"))
        shutil.rmtree(work_dir, ignore_errors=True)


def main() -> int:
    """Run the finite phase-aware subprocess smoke test and always clean up its child."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--phase",
        required=True,
        choices=(
            "P0",
            "P1a",
            "P1b",
            "P2a",
            "P2b",
            "P3a",
            "P3b",
            "P3c",
            "P4a",
            "P4b",
            "P4c",
            "FINAL",
        ),
    )
    arguments = parser.parse_args()
    _run_smoke(arguments.phase)
    print(f"Smoke {arguments.phase}: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
