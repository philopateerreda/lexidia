"""Import a legacy words table into an existing frozen Lexidia user_words schema."""

import argparse
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

if __package__:
    from scripts._bootstrap import reexecute_in_venv
else:
    from _bootstrap import reexecute_in_venv

reexecute_in_venv()

from sqlalchemy import text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

import backend.app.core.database as database  # noqa: E402
from backend.app.core.config import get_settings  # noqa: E402
from backend.app.core.constants import DEFAULT_USER_ID  # noqa: E402


def read_legacy_words(path: Path) -> list[tuple[str, str | None]]:
    """Read and deduplicate legacy word/lemma and optional POS values read-only."""
    source_path = path.expanduser().resolve()
    if not source_path.is_file():
        raise FileNotFoundError(f"Legacy database does not exist: {source_path}")
    connection = sqlite3.connect(f"file:{source_path.as_posix()}?mode=ro", uri=True)
    try:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(words)")}
        if not columns or not ({"lemma", "word"} & columns):
            raise ValueError("Legacy database must contain words.lemma or words.word.")
        lemma_column = "lemma" if "lemma" in columns else "word"
        pos_expression = "pos" if "pos" in columns else "NULL"
        query = f"SELECT {lemma_column}, {pos_expression} FROM words"  # noqa: S608
        rows = connection.execute(query).fetchall()
    finally:
        connection.close()
    return sorted({(str(lemma).strip().lower(), pos) for lemma, pos in rows if str(lemma).strip()})


def _validate_target(session: Session) -> None:
    columns = {row[1] for row in session.execute(text("PRAGMA table_info(user_words)"))}
    required = {"user_id", "lemma", "pos", "status", "source", "created_at"}
    if not required.issubset(columns):
        raise RuntimeError("The target database does not yet have the frozen user_words schema.")
    marker = session.execute(
        text("SELECT id FROM users WHERE id = :user_id"),
        {"user_id": DEFAULT_USER_ID},
    )
    if marker.first() is None:
        raise RuntimeError(
            "The default local user is missing; start the migrated application first."
        )


def import_legacy_words(legacy_path: Path, database_url: str) -> int:
    """Insert unique legacy lemmas as learning/manual and return attempted row count."""
    rows = read_legacy_words(legacy_path)
    database.configure_database(database_url)
    timestamp = datetime.now(UTC).replace(tzinfo=None).isoformat(timespec="microseconds")
    statement = text(
        "INSERT OR IGNORE INTO user_words "
        "(user_id, lemma, pos, status, source, context_sentence, "
        "is_target, mastery_weight, created_at) "
        "VALUES (:user_id, :lemma, :pos, 'learning', 'manual', NULL, 0, 0.0, :created_at)"
    )
    with database.SessionLocal() as session:
        _validate_target(session)
        with database.write_transaction(session):
            session.execute(
                statement,
                [
                    {
                        "user_id": DEFAULT_USER_ID,
                        "lemma": lemma,
                        "pos": pos,
                        "created_at": timestamp,
                    }
                    for lemma, pos in rows
                ],
            )
    return len(rows)


def main() -> int:
    """Import an explicitly selected legacy database without modifying its source."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("legacy_db", type=Path)
    parser.add_argument("--database-url", default=get_settings().DATABASE_URL)
    arguments = parser.parse_args()
    count = import_legacy_words(arguments.legacy_db, arguments.database_url)
    print(f"Imported or skipped {count} unique legacy lemmas idempotently.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
