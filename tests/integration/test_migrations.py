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
    """Its own revision creates only P1a tables, FTS5, and frozen spine fields."""
    path = tmp_path / "fresh.db"
    url = f"sqlite:///{path.as_posix()}"
    upgrade(url, "20261206_0002")
    upgrade(url, "20261206_0002")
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


def test_p1b_migration_adds_only_frozen_chat_schema(tmp_path: Path) -> None:
    """Revision 0003 adds two chat tables without later character/media/calibration fields."""
    path = tmp_path / "p1b.db"
    url = f"sqlite:///{path.as_posix()}"
    upgrade(url, "20261206_0003")
    upgrade(url, "20261206_0003")
    connection = sqlite3.connect(path)
    try:
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        session_columns = {row[1] for row in connection.execute("PRAGMA table_info(chat_sessions)")}
        message_columns = {row[1] for row in connection.execute("PRAGMA table_info(chat_messages)")}
        user_columns = {row[1] for row in connection.execute("PRAGMA table_info(users)")}
        version = connection.execute("SELECT version_num FROM alembic_version").fetchone()
        foreign_keys = list(connection.execute("PRAGMA foreign_key_list(chat_messages)"))
    finally:
        connection.close()
    assert {"chat_sessions", "chat_messages", "user_words", "review_logs"} <= tables
    assert session_columns == {"id", "user_id", "title", "mode", "created_at"}
    assert message_columns == {"id", "session_id", "role", "content", "meta", "created_at"}
    assert "cefr_estimate" not in user_columns
    assert not {"character_id", "media_source_id"} & session_columns
    assert not {"media_sources", "characters", "word_images"} & tables
    assert version == ("20261206_0003",)
    assert foreign_keys and foreign_keys[0][3] == "session_id"


def test_p2a_migration_adds_user_calibration_fields(tmp_path: Path) -> None:
    """Revision 0004 adds approximate user CEFR calibration columns without later tables."""
    path = tmp_path / "p2a.db"
    url = f"sqlite:///{path.as_posix()}"
    upgrade(url, "20261207_0004")
    upgrade(url, "20261207_0004")
    connection = sqlite3.connect(path)
    try:
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        user_columns = {row[1] for row in connection.execute("PRAGMA table_info(users)")}
        version = connection.execute("SELECT version_num FROM alembic_version").fetchone()
    finally:
        connection.close()
    assert user_columns == {"id", "username", "cefr_estimate", "calibrated_at", "created_at"}
    assert not {"media_sources", "characters", "word_images", "error_logs"} & tables
    assert version == ("20261207_0004",)


def test_p3a_migration_creates_media_tables(tmp_path: Path) -> None:
    """Revision 0005 adds media tables without later character/image/fault tables."""
    path = tmp_path / "p3a.db"
    url = f"sqlite:///{path.as_posix()}"
    upgrade(url, "20261207_0005")
    upgrade(url, "20261207_0005")
    connection = sqlite3.connect(path)
    try:
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        media_columns = {row[1] for row in connection.execute("PRAGMA table_info(media_sources)")}
        version = connection.execute("SELECT version_num FROM alembic_version").fetchone()
    finally:
        connection.close()
    assert {"media_sources", "media_words"} <= tables
    assert "summary" not in media_columns
    assert not {"characters", "word_images", "error_logs"} & tables
    assert version == ("20261207_0005",)


def test_p3b_migration_adds_characters_summary_and_chat_links(tmp_path: Path) -> None:
    """Revision 0006 adds characters, media summary, and chat foreign keys without P3c+ tables."""
    path = tmp_path / "p3b.db"
    url = f"sqlite:///{path.as_posix()}"
    upgrade(url, "20261207_0006")
    upgrade(url, "20261207_0006")
    connection = sqlite3.connect(path)
    try:
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        media_columns = {row[1] for row in connection.execute("PRAGMA table_info(media_sources)")}
        session_columns = {row[1] for row in connection.execute("PRAGMA table_info(chat_sessions)")}
        version = connection.execute("SELECT version_num FROM alembic_version").fetchone()
    finally:
        connection.close()
    assert "characters" in tables
    assert "summary" in media_columns
    assert {"character_id", "media_source_id"} <= session_columns
    assert not {"word_images", "error_logs", "milestones"} & tables
    assert version == ("20261207_0006",)


def test_p3c_migration_adds_word_images_and_chosen_image_fk(tmp_path: Path) -> None:
    """Revision 0007 creates word_images and user_words.chosen_image_id without P4+ tables."""
    path = tmp_path / "p3c.db"
    url = f"sqlite:///{path.as_posix()}"
    upgrade(url, "20261207_0007")
    upgrade(url, "20261207_0007")
    connection = sqlite3.connect(path)
    try:
        tables, columns, version = _schema(path)
        image_columns = {row[1] for row in connection.execute("PRAGMA table_info(word_images)")}
    finally:
        connection.close()
    assert "word_images" in tables
    assert "chosen_image_id" in columns
    assert {"id", "lemma", "prompt", "prompt_hash", "provider", "filename", "content_type"} <= (
        image_columns
    )
    assert not {"error_logs", "error_category_stats", "milestones"} & tables
    assert version == ("20261207_0007",)


def test_p4a_migration_creates_fault_analytics_and_milestones(tmp_path: Path) -> None:
    """Head 0008 creates error_logs, error_category_stats, and milestones."""
    path = tmp_path / "p4a.db"
    url = f"sqlite:///{path.as_posix()}"
    upgrade(url)
    upgrade(url)
    tables, _columns, version = _schema(path)
    assert {"error_logs", "error_category_stats", "milestones"} <= tables
    assert version == ("20261207_0008",)
