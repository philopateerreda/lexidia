"""Unit tests for P4c phonetics seeds, cmudict lookup, symbol match, and minimal pairs."""

from backend.app.services.phonetics.drills import (
    generate_minimal_pair_drills,
    generate_symbol_match_drills,
)
from backend.app.services.phonetics.seeds import (
    load_arpabet_inventory,
    load_minimal_pairs,
    load_simple_symbols,
)
from backend.app.services.phonetics.service import get_phonetics_chart, get_pronunciation


def test_phonetics_seed_inventory_completeness() -> None:
    """Curated phonetics seeds cover full ARPABET/IPA mapping and at least 40 minimal pairs."""
    inventory = load_arpabet_inventory()
    simple = load_simple_symbols()
    pairs = load_minimal_pairs()
    assert len(inventory) >= 39
    for item in inventory:
        assert item["ipa"] in simple
    assert len(pairs) >= 40
    assert len({pair["contrast_group"] for pair in pairs}) >= 8


def test_pronunciation_lookup_and_not_found() -> None:
    """cmudict breakdown returns real IPA/respelling and clean not-found fallback."""
    found = get_pronunciation("apple")
    assert found.found is True
    assert found.ipa is not None and found.ipa.startswith("/") and found.ipa.endswith("/")
    assert found.simplified
    assert len(found.phonemes) >= 3

    missing = get_pronunciation("zxqvnotaword")
    assert missing.found is False
    assert missing.ipa is None
    assert missing.phonemes == []


def test_phonetics_chart_symbol_and_expanded_minimal_pair_drills() -> None:
    """Chart, symbol match, and Zipf-filtered cmudict expansion work offline."""
    chart = get_phonetics_chart()
    assert len(chart.vowels) >= 12
    assert len(chart.consonants) >= 22
    assert "scoring is out of scope" in chart.scope_note.lower()

    sym_drills = generate_symbol_match_drills(limit=6)
    assert len(sym_drills.items) == 6
    for item in sym_drills.items:
        assert any(choice.ipa == item.correct_ipa for choice in item.choices)

    expanded = generate_minimal_pair_drills(expand=True, limit=30)
    assert any(item.source == "curated" for item in expanded.items)
    assert any(item.source == "cmudict_expanded" for item in expanded.items)
