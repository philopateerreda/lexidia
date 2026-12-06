"""Fixture-only verification of the optional legacy vocabulary importer."""

import sqlite3
from pathlib import Path

from scripts.import_legacy_vocab import import_legacy_words, read_legacy_words


def _create_source(path: Path) -> None:
    connection = sqlite3.connect(path)
    with connection:
        connection.execute("CREATE TABLE words (word TEXT, lemma TEXT, pos TEXT)")
        connection.executemany(
            "INSERT INTO words VALUES (?, ?, ?)",
            [("Running", "running", "VERB"), ("Cats", "cats", "NOUN"), ("Cats", "cats", "NOUN")],
        )
    connection.close()


def _create_target(path: Path) -> None:
    connection = sqlite3.connect(path)
    with connection:
        connection.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT)")
        connection.execute("INSERT INTO users VALUES (1, 'local')")
        connection.execute(
            "CREATE TABLE user_words ("
            "id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, lemma TEXT NOT NULL, "
            "pos TEXT, status TEXT NOT NULL, source TEXT NOT NULL, context_sentence TEXT, "
            "is_target BOOLEAN NOT NULL, mastery_weight FLOAT NOT NULL, "
            "created_at DATETIME NOT NULL, "
            "CONSTRAINT user_lemma UNIQUE (user_id, lemma))"
        )
    connection.close()


def test_legacy_import_is_deduplicated_and_idempotent(tmp_path: Path) -> None:
    """Legacy rows become learning/manual entries and a repeated import adds no duplicates."""
    source = tmp_path / "legacy.db"
    target = tmp_path / "target.db"
    _create_source(source)
    _create_target(target)
    url = f"sqlite:///{target.as_posix()}"
    assert read_legacy_words(source) == [("cats", "NOUN"), ("running", "VERB")]
    assert import_legacy_words(source, url) == 2
    assert import_legacy_words(source, url) == 2
    connection = sqlite3.connect(target)
    try:
        rows = connection.execute(
            "SELECT lemma, pos, status, source FROM user_words ORDER BY lemma"
        ).fetchall()
    finally:
        connection.close()
    assert rows == [
        ("cats", "NOUN", "learning", "manual"),
        ("running", "VERB", "learning", "manual"),
    ]


def test_source_database_is_not_modified(tmp_path: Path) -> None:
    """Reading the legacy source does not change its bytes or timestamp resolution contract."""
    source = tmp_path / "legacy.db"
    _create_source(source)
    before = source.read_bytes()
    read_legacy_words(source)
    assert source.read_bytes() == before
