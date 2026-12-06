"""Import an Oxford, Kaikki, generic/OPTED, or CEFR dictionary dataset."""

import argparse

if __package__:
    from scripts._bootstrap import reexecute_in_venv
else:
    from _bootstrap import reexecute_in_venv

reexecute_in_venv()

import backend.app.core.database as database  # noqa: E402
from backend.app.core.config import get_settings  # noqa: E402
from backend.app.services.dictionary.importer import FORMATS, import_dictionary  # noqa: E402
from scripts.migrate import upgrade  # noqa: E402


def main() -> int:
    """Parse import options, migrate, stream the selected file, and report counters."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path")
    parser.add_argument("--format", choices=FORMATS, default="auto")
    parser.add_argument("--minimum-zipf", type=float, default=2.0)
    arguments = parser.parse_args()
    settings = get_settings()
    upgrade(settings.DATABASE_URL)
    database.configure_database(settings.DATABASE_URL)
    with database.SessionLocal() as session:
        stats = import_dictionary(session, arguments.path, arguments.format, arguments.minimum_zipf)
    print(
        f"Import complete: seen={stats.seen} inserted={stats.inserted} "
        f"duplicates={stats.duplicates} malformed={stats.malformed} updated={stats.updated}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
