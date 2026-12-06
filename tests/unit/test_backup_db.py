"""SQLite backup behavior tests."""

import sqlite3
from pathlib import Path

import pytest

from scripts.backup_db import backup_database, sqlite_path


def test_backup_preserves_rows_and_passes_integrity(tmp_path: Path) -> None:
    """The online backup API creates a distinct, queryable copy."""
    source = tmp_path / "source.db"
    destination = tmp_path / "backups" / "copy.db"
    connection = sqlite3.connect(source)
    with connection:
        connection.execute("CREATE TABLE entries (value TEXT)")
        connection.execute("INSERT INTO entries VALUES ('kept')")
    connection.close()
    result = backup_database(f"sqlite:///{source.as_posix()}", destination)
    copied = sqlite3.connect(result)
    try:
        assert copied.execute("SELECT value FROM entries").fetchone() == ("kept",)
        assert copied.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    finally:
        copied.close()


def test_backup_rejects_missing_and_non_sqlite_sources(tmp_path: Path) -> None:
    """Invalid backup sources fail explicitly instead of creating empty databases."""
    with pytest.raises(ValueError):
        sqlite_path("postgresql://localhost/lexidia")
    with pytest.raises(FileNotFoundError):
        backup_database(f"sqlite:///{(tmp_path / 'missing.db').as_posix()}")
