"""Fixture-driven importer, enrichment, streaming, and starter-data tests."""

import gzip
from pathlib import Path

import nltk
import pytest
from nltk.corpus import wordnet as wn
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.core.errors import ValidationFailed
from backend.app.services.dictionary.enrichment import enrich_cefr, enrich_ipa
from backend.app.services.dictionary.importer import detect_format, import_dictionary
from backend.app.services.dictionary.starter import STARTER_SOURCE, iter_starter_records
from backend.app.services.dictionary.storage import dictionary_count

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "dictionary"


def test_oxford_csv_is_trimmed_deduplicated_and_idempotent(db_session: Session) -> None:
    """Oxford aliases load IPA/CEFR/examples/collocations and repeat cleanly."""
    first = import_dictionary(db_session, FIXTURES / "oxford.csv")
    second = import_dictionary(db_session, FIXTURES / "oxford.csv")
    assert (first.inserted, first.duplicates, first.malformed) == (3, 1, 1)
    assert (second.inserted, second.duplicates) == (0, 4)
    assert dictionary_count(db_session) == 3
    row = db_session.execute(
        text(
            "SELECT ipa, cefr_level, collocations FROM dictionary_entries "
            "WHERE headword_lower='run'"
        )
    ).one()
    assert row[0] == "/rʌn/"
    assert row[1] == "A2"
    assert "run fast" in row[2]


def test_generic_opted_and_enrichment_csv_formats(db_session: Session) -> None:
    """Generic and OPTED schemas auto-detect and real enrichment updates existing rows."""
    assert detect_format(FIXTURES / "generic.csv") == "generic"
    assert detect_format(FIXTURES / "cefr.csv") == "cefr"
    import_dictionary(db_session, FIXTURES / "generic.csv")
    import_dictionary(db_session, FIXTURES / "opted.csv", "opted")
    cefr = enrich_cefr(db_session, FIXTURES / "cefr.csv")
    ipa = enrich_ipa(db_session, FIXTURES / "ipa.csv")
    assert dictionary_count(db_session) == 3
    assert cefr.updated == 2
    assert ipa.updated == 2
    rows = db_session.execute(
        text("SELECT cefr_level, ipa FROM dictionary_entries WHERE headword_lower='apple'")
    ).one()
    assert rows == ("A1", "/ˈæpəl/")


@pytest.mark.parametrize("compressed", [False, True])
def test_kaikki_streams_english_zipf_and_malformed_rows(
    db_session: Session, tmp_path: Path, compressed: bool
) -> None:
    """JSONL and gzip variants filter non-English/rare rows and tolerate bad lines."""
    source = FIXTURES / "kaikki.jsonl"
    path = tmp_path / ("kaikki.jsonl.gz" if compressed else "kaikki.jsonl")
    if compressed:
        with gzip.open(path, "wb") as target:
            target.write(source.read_bytes())
    else:
        path.write_bytes(source.read_bytes())
    stats = import_dictionary(db_session, path)
    assert (stats.seen, stats.inserted, stats.filtered, stats.malformed) == (5, 1, 2, 2)
    assert db_session.execute(text("SELECT headword, ipa FROM dictionary_entries")).all() == [
        ("run", "/ɹʌn/")
    ]


def test_malformed_and_unsupported_files_fail_safely(db_session: Session, tmp_path: Path) -> None:
    """Empty CSVs and unsupported suffixes report validation errors without writes."""
    empty = tmp_path / "empty.csv"
    empty.write_text("", encoding="utf-8")
    with pytest.raises(ValidationFailed):
        import_dictionary(db_session, empty)
    unsupported = tmp_path / "dictionary.xml"
    unsupported.write_text("<xml />", encoding="utf-8")
    with pytest.raises(ValidationFailed):
        import_dictionary(db_session, unsupported)
    with pytest.raises(ValidationFailed):
        import_dictionary(db_session, tmp_path / "missing.csv")
    assert dictionary_count(db_session) == 0


def test_starter_uses_only_real_wordnet_and_labels_approximate_cefr() -> None:
    """Every sampled starter gloss is a real WordNet definition with cmudict IPA."""
    resource = Path(__file__).resolve().parents[2] / "data" / "cache" / "nltk_data"
    nltk.data.path.insert(0, str(resource))
    records = list(iter_starter_records(8))
    assert len(records) == 8
    for record in records:
        assert record.definition in {synset.definition() for synset in wn.synsets(record.headword)}
        assert record.ipa and record.zipf_score and record.cefr_level
        assert record.source == STARTER_SOURCE
        assert "approximate" in record.source
