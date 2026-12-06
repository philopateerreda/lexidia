"""Enrich existing dictionary definitions with IPA from a generic CSV."""

import argparse
from pathlib import Path

if __package__:
    from scripts._bootstrap import reexecute_in_venv
else:
    from _bootstrap import reexecute_in_venv

reexecute_in_venv()

import backend.app.core.database as database  # noqa: E402
from backend.app.core.config import get_settings  # noqa: E402
from backend.app.services.dictionary.enrichment import enrich_ipa  # noqa: E402
from scripts.migrate import upgrade  # noqa: E402


def main() -> int:
    """Apply an auto-detected IPA enrichment CSV idempotently."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    arguments = parser.parse_args()
    settings = get_settings()
    upgrade(settings.DATABASE_URL)
    database.configure_database(settings.DATABASE_URL)
    with database.SessionLocal() as session:
        stats = enrich_ipa(session, arguments.path)
    print(f"IPA enrichment complete: seen={stats.seen} updated={stats.updated}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
