"""P0 and P1a fresh-database migration and FTS5 trigger verification."""

import sqlite3
from pathlib import Path

from scripts.migrate import upgrade


def _schema(path: Path) -> tuple[set[str], set[str], tuple[str]]:
    connection = sqlite3.connect(path)
    try:
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        columns = {row[1] for row in connection.execute("PRAGMA table_info(user_words)")}
        version = connection.execute("SELECT version_num FROM alembic_version").fetchone()
        return tables, columns, version
    finally:
        connection.close()


def test_p0_revision_remains_explicitly_reproducible(tmp_path: Path) -> None:
    """The verified P0 revision still creates only users at its own boundary."""
    path = tmp_path / "p0.db"
    upgrade(f"sqlite:///{path.as_posix()}", "20261206_0001")
    tables, _columns, version = _schema(path)
    assert tables == {"users", "alembic_version"}
    assert version == ("20261206_0001",)


def test_p1a_migration_is_fresh_idempotent_and_frozen(tmp_path: Path) -> None:
    """Head creates only P1a tables, FTS5, and all frozen spine fields."""
    path = tmp_path / "fresh.db"
    url = f"sqlite:///{path.as_posix()}"
    upgrade(url)
    upgrade(url)
    tables, columns, version = _schema(path)
    assert tables == {
        "users",
        "dictionary_entries",
        "dictionary_fts",
        "dictionary_fts_data",
        "dictionary_fts_idx",
        "dictionary_fts_docsize",
        "dictionary_fts_config",
        "user_words",
        "review_logs",
        "alembic_version",
    }
    assert columns == {
        "id",
        "user_id",
        "lemma",
        "dictionary_entry_id",
        "pos",
        "status",
        "source",
        "source_ref_id",
        "context_sentence",
        "is_target",
        "mastery_weight",
        "last_used_at",
        "fsrs_card",
        "due",
        "state",
        "last_review",
        "created_at",
    }
    assert version == ("20261206_0002",)
    connection = sqlite3.connect(path)
    try:
        triggers = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='trigger'")
        }
        forbidden = {"chat_sessions", "chat_messages", "media_sources", "characters", "word_images"}
        assert not tables & forbidden
    finally:
        connection.close()
    assert triggers == {"dictionary_fts_insert", "dictionary_fts_delete", "dictionary_fts_update"}
