"""Fresh-database migration verification."""

import sqlite3
from pathlib import Path

from scripts.migrate import upgrade


def test_initial_migration_is_fresh_and_idempotent(tmp_path: Path) -> None:
    """Alembic creates only P0 tables and records the expected revision."""
    path = tmp_path / "fresh.db"
    url = f"sqlite:///{path.as_posix()}"
    upgrade(url)
    upgrade(url)
    connection = sqlite3.connect(path)
    try:
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        columns = {row[1] for row in connection.execute("PRAGMA table_info(users)")}
        version = connection.execute("SELECT version_num FROM alembic_version").fetchone()
    finally:
        connection.close()
    assert tables == {"users", "alembic_version"}
    assert columns == {"id", "username", "created_at"}
    assert version == ("20261206_0001",)
