"""Idempotent CEFR and pronunciation enrichment for existing definitions."""

from collections.abc import Callable, Iterator
from pathlib import Path

from sqlalchemy import update
from sqlalchemy.orm import Session

from backend.app.core.constants import CEFR_LEVELS
from backend.app.core.database import write_transaction
from backend.app.models.dictionary import DictionaryEntry
from backend.app.services.dictionary.records import ImportStats
from backend.app.services.dictionary.sources import _CEFR, _IPA, iter_csv_pairs


def _enrich(
    session: Session,
    pairs: Iterator[tuple[str, str]],
    column: str,
    normalize: Callable[[str], str | None],
) -> ImportStats:
    stats = ImportStats()
    seen: set[tuple[str, str]] = set()
    for word, value in pairs:
        stats.seen += 1
        normalized = normalize(value)
        if normalized is None:
            continue
        key = (word, normalized)
        if key in seen:
            continue
        seen.add(key)
        statement = (
            update(DictionaryEntry)
            .where(DictionaryEntry.headword_lower == word)
            .values({column: normalized})
        )
        with write_transaction(session):
            result = session.execute(statement)
        stats.updated += max(result.rowcount, 0)
    return stats


def enrich_cefr(session: Session, path: str | Path) -> ImportStats:
    """Apply validated uppercase A1-C2 labels from an enrichment CSV."""

    def _normalize(value: str) -> str | None:
        return value.upper() if value.upper() in CEFR_LEVELS else None

    return _enrich(session, iter_csv_pairs(Path(path), _CEFR), "cefr_level", _normalize)


def enrich_ipa(session: Session, path: str | Path) -> ImportStats:
    """Apply non-empty IPA pronunciations from an auto-detected generic CSV."""
    return _enrich(session, iter_csv_pairs(Path(path), _IPA), "ipa", lambda value: value)
