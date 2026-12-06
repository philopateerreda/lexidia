"""Create and integrity-check a consistent SQLite online backup."""

import argparse
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

if __package__:
    from scripts._bootstrap import ROOT, reexecute_in_venv
else:
    from _bootstrap import ROOT, reexecute_in_venv

reexecute_in_venv()

from sqlalchemy.engine import make_url  # noqa: E402

from backend.app.core.config import get_settings  # noqa: E402


def sqlite_path(database_url: str) -> Path:
    """Resolve a local SQLite URL and reject non-SQLite databases."""
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:":
        raise ValueError("Backups require a file-backed SQLite DATABASE_URL.")
    path = Path(url.database).expanduser()
    return path.resolve() if path.is_absolute() else (ROOT / path).resolve()


def backup_database(database_url: str, output: Path | None = None) -> Path:
    """Copy a file-backed SQLite database using sqlite3.Connection.backup."""
    source_path = sqlite_path(database_url)
    if not source_path.is_file():
        raise FileNotFoundError(f"SQLite database does not exist: {source_path}")
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    destination = output or get_settings().DATA_DIR / "backups" / f"lexidia_{timestamp}.db"
    destination = destination.resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination == source_path or destination.exists():
        raise ValueError("Backup destination must be a new path different from the source.")
    source = sqlite3.connect(f"file:{source_path.as_posix()}?mode=ro", uri=True)
    target = sqlite3.connect(destination)
    try:
        source.backup(target)
        result = target.execute("PRAGMA integrity_check").fetchone()
        if result is None or result[0] != "ok":
            raise RuntimeError("Backup integrity check failed.")
    finally:
        target.close()
        source.close()
    return destination


def main() -> int:
    """Run one backup with an optional explicit destination path."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", default=get_settings().DATABASE_URL)
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()
    result = backup_database(arguments.database_url, arguments.output)
    print(f"Backup created and verified: {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
