"""Pluggable dictionary import entry point and source auto-detection."""

from pathlib import Path

from sqlalchemy.orm import Session

from backend.app.core.constants import KAIKKI_MIN_ZIPF
from backend.app.core.errors import ValidationFailed
from backend.app.services.dictionary.enrichment import enrich_cefr
from backend.app.services.dictionary.records import ImportStats
from backend.app.services.dictionary.sources import (
    csv_fields,
    iter_csv_records,
    iter_kaikki_records,
)
from backend.app.services.dictionary.storage import rebuild_fts, write_dictionary_records

FORMATS = ("auto", "oxford", "kaikki", "generic", "opted", "cefr")


def detect_format(path: Path) -> str:
    """Detect Kaikki by suffix and CEFR-only versus definition CSV by headers."""
    lowered = path.name.lower()
    if lowered.endswith((".jsonl", ".jsonl.gz")):
        return "kaikki"
    if not lowered.endswith(".csv"):
        raise ValidationFailed("Supported inputs are CSV, JSONL, and JSONL.GZ.")
    fields = set(csv_fields(path))
    has_word = bool(fields & {"word", "headword", "lemma", "term", "entry"})
    has_definition = bool(fields & {"definition", "meaning", "gloss", "description"})
    if has_word and not has_definition and fields & {"cefr", "cefr_level", "level"}:
        return "cefr"
    return "oxford" if fields & {"collocations", "collocation", "ipa", "phonetic"} else "generic"


def import_dictionary(
    session: Session,
    path: str | Path,
    source_format: str = "auto",
    minimum_zipf: float = KAIKKI_MIN_ZIPF,
) -> ImportStats:
    """Stream one supported dataset, deduplicate writes, and synchronize FTS5."""
    source = Path(path)
    if not source.is_file():
        raise ValidationFailed(f"Dictionary input does not exist: {source}")
    selected = detect_format(source) if source_format == "auto" else source_format
    if selected not in FORMATS:
        raise ValidationFailed(f"Unsupported dictionary format: {source_format}")
    if selected == "cefr":
        return enrich_cefr(session, source)
    stats = ImportStats()
    if selected == "kaikki":
        records = iter_kaikki_records(source, stats, minimum_zipf)
    else:
        records = iter_csv_records(source, selected, stats)
    write_dictionary_records(session, records, stats)
    rebuild_fts(session)
    return stats
