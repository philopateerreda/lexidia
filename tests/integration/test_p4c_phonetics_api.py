"""Integration tests for P4c phonetics API routes and clean error handling."""

from fastapi.testclient import TestClient


def test_p4c_phonetics_chart_lookup_and_drills_endpoints(client: TestClient) -> None:
    """Phonetics API serves grouped chart, pronunciation lookup, and both drill modes."""
    chart = client.get("/api/phonetics/chart")
    assert chart.status_code == 200
    chart_body = chart.json()
    assert len(chart_body["vowels"]) >= 12
    assert len(chart_body["consonants"]) >= 22
    assert "web speech tts" in chart_body["audio_note"].lower()
    assert "out of scope" in chart_body["scope_note"].lower()

    found = client.get("/api/phonetics/pronounce/thought")
    assert found.status_code == 200
    assert found.json()["found"] is True
    assert found.json()["ipa"]
    assert found.json()["simplified"]
    assert len(found.json()["phonemes"]) >= 2

    not_found = client.get("/api/phonetics/pronounce/zxqvnotaword")
    assert not_found.status_code == 200
    assert not_found.json()["found"] is False

    invalid = client.get("/api/phonetics/pronounce/12345")
    assert invalid.status_code == 422

    sym = client.get("/api/phonetics/drills/symbol-match", params={"limit": 5})
    assert sym.status_code == 200
    assert len(sym.json()["items"]) == 5

    pairs = client.get("/api/phonetics/drills/minimal-pairs", params={"expand": True, "limit": 20})
    assert pairs.status_code == 200
    assert len(pairs.json()["contrast_groups"]) >= 8
    assert len(pairs.json()["items"]) == 20
