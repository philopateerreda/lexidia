"""Chunked, idempotent dictionary writes and safe FTS5 rebuilding."""

from collections.abc import Iterable
from itertools import islice

from sqlalchemy import func, select, text
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from backend.app.core.constants import IMPORT_CHUNK_SIZE
from backend.app.core.database import write_transaction
from backend.app.models.dictionary import DictionaryEntry
from backend.app.services.dictionary.records import DictionaryRecord, ImportStats


def _values(records: list[DictionaryRecord]) -> list[dict[str, object]]:
    return [
        {
            "headword": record.headword,
            "headword_lower": record.headword.lower(),
            "pos": record.pos,
            "definition": record.definition,
            "ipa": record.ipa,
            "cefr_level": record.cefr_level,
            "zipf_score": record.zipf_score,
            "example_sentence": record.example_sentence,
            "collocations": record.collocations,
            "source": record.source,
        }
        for record in records
    ]


def _write_batch(session: Session, records: list[DictionaryRecord]) -> int:
    statement = (
        insert(DictionaryEntry)
        .values(_values(records))
        .on_conflict_do_nothing(index_elements=("headword_lower", "definition"))
    )
    with write_transaction(session):
        result = session.execute(statement)
    return max(result.rowcount, 0)


def write_dictionary_records(
    session: Session, records: Iterable[DictionaryRecord], stats: ImportStats | None = None
) -> ImportStats:
    """Insert normalized records in bounded chunks using the database dedup key."""
    report = stats or ImportStats()
    iterator = iter(records)
    while True:
        batch = list(islice(iterator, IMPORT_CHUNK_SIZE))
        if not batch:
            break
        local_keys = {(item.headword.lower(), item.definition) for item in batch}
        report.duplicates += len(batch) - len(local_keys)
        unique = list({(item.headword.lower(), item.definition): item for item in batch}.values())
        inserted = _write_batch(session, unique)
        report.inserted += inserted
        report.duplicates += len(unique) - inserted
        report.batches += 1
        for item in unique:
            report.source_counts[item.source] = report.source_counts.get(item.source, 0) + 1
    return report


def rebuild_fts(session: Session) -> None:
    """Rebuild external-content FTS5 from authoritative rows in one transaction."""
    columns = "headword, definition, example_sentence, collocations"
    with write_transaction(session):
        session.execute(text("DELETE FROM dictionary_fts"))
        session.execute(
            text(
                f"INSERT INTO dictionary_fts(rowid, {columns}) "
                f"SELECT id, {columns} FROM dictionary_entries"
            )
        )


def dictionary_count(session: Session) -> int:
    """Return the number of deduplicated dictionary definitions."""
    return int(session.scalar(select(func.count()).select_from(DictionaryEntry)) or 0)
