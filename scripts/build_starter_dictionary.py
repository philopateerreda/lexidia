"""Populate a real local starter dictionary and import available raw datasets."""

import argparse

if __package__:
    from scripts._bootstrap import reexecute_in_venv
else:
    from _bootstrap import reexecute_in_venv

reexecute_in_venv()

import backend.app.core.database as database  # noqa: E402
from backend.app.core.config import get_settings  # noqa: E402
from backend.app.services.dictionary.starter import build_starter_dictionary  # noqa: E402
from scripts.migrate import upgrade  # noqa: E402


def main() -> int:
    """Build the offline fallback only when raw data is absent, unless forced."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--include-starter", action="store_true")
    arguments = parser.parse_args()
    settings = get_settings()
    settings.ensure_data_directories()
    upgrade(settings.DATABASE_URL)
    database.configure_database(settings.DATABASE_URL)
    with database.SessionLocal() as session:
        result = build_starter_dictionary(session, settings.DATA_DIR, arguments.include_starter)
    print(
        f"Dictionary ready: raw_files={result.raw_files} "
        f"starter_inserted={result.starter_inserted} total_definitions={result.total_entries}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
