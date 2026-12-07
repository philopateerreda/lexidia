"""Integration tests for P4a silent background faults, penalties, milestones, and drills."""

from fastapi.testclient import TestClient

import backend.app.core.database as database
from backend.app.core.constants import MILESTONE_CLEAN_MESSAGES
from backend.app.core.database import write_transaction
from backend.app.models.word import UserWord
from tests.conftest import db_session  # noqa: F401


def test_p4a_silent_chat_fault_penalty_milestones_and_drills(client: TestClient) -> None:
    """Chat triggers background fault logging, mastery penalty, milestones, and drills."""
    empty_summary = client.get("/api/faults/summary")
    assert empty_summary.status_code == 200
    assert empty_summary.json()["total_errors"] == 0
    empty_drills = client.get("/api/faults/drills")
    assert empty_drills.status_code == 200
    assert empty_drills.json() == {"has_errors": False, "items": []}

    created_word = client.post("/api/words", json={"lemma": "depend"}).json()["word"]
    with database.SessionLocal() as session, write_transaction(session):
        row = session.get(UserWord, created_word["id"])
        assert row is not None
        row.mastery_weight = 0.8

    chat = client.post("/api/chat/sessions", json={"title": "Faults Check"}).json()
    for index in range(3):
        reply = client.post(
            f"/api/chat/sessions/{chat['id']}/messages",
            json={"content": f"In situation {index + 1}, I really depend of your clear guidance."},
        )
        assert reply.status_code == 200

    with database.SessionLocal() as session:
        word = session.get(UserWord, created_word["id"])
        assert word is not None
        assert word.mastery_weight < 0.8

    for turn in range(MILESTONE_CLEAN_MESSAGES + 1):
        clean_reply = client.post(
            f"/api/chat/sessions/{chat['id']}/messages",
            json={"content": f"Turn {turn + 1}: clear communication builds lasting confidence."},
        )
        assert clean_reply.status_code == 200

    summary = client.get("/api/faults/summary").json()
    assert summary["total_errors"] == 3
    assert summary["total_milestones"] == 1
    assert summary["categories"][0]["category"] == "preposition"
    assert summary["categories"][0]["milestone_achieved"] is True
    assert len(summary["milestones"]) == 1
    assert len(summary["recent_errors"]) == 3

    drills = client.get("/api/faults/drills", params={"mode": "mixed", "limit": 4})
    assert drills.status_code == 200
    drill_items = drills.json()["items"]
    assert len(drill_items) == 3
    modes = {item["mode"] for item in drill_items}
    assert modes == {"fix_sentence", "choose_correct"}

    first_id = drill_items[0]["error_id"]
    ok_ans = client.post(
        f"/api/faults/drills/{first_id}/answer",
        json={"mode": "fix_sentence", "answer": "Depend on!"},
    )
    assert ok_ans.status_code == 200
    assert ok_ans.json()["correct"] is True

    bad_ans = client.post(
        f"/api/faults/drills/{first_id}/answer",
        json={"mode": "choose_correct", "answer": "depend of"},
    )
    assert bad_ans.status_code == 200
    assert bad_ans.json()["correct"] is False
    assert bad_ans.json()["expected_correction"] == "depend on"

    assert (
        client.post(
            "/api/faults/drills/99999/answer",
            json={"mode": "fix_sentence", "answer": "depend on"},
        ).status_code
        == 404
    )
