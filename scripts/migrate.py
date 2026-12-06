"""Apply Alembic migrations to the configured SQLite database."""

import argparse

if __package__:
    from scripts._bootstrap import ROOT, reexecute_in_venv
else:
    from _bootstrap import ROOT, reexecute_in_venv

reexecute_in_venv()

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402

from backend.app.core.config import get_settings  # noqa: E402


def upgrade(database_url: str | None = None, revision: str = "head") -> None:
    """Upgrade the selected database using the checked-in Alembic environment."""
    config = Config(str(ROOT / "backend" / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "backend" / "migrations"))
    config.set_main_option("sqlalchemy.url", database_url or get_settings().DATABASE_URL)
    command.upgrade(config, revision)


def main() -> int:
    """Parse migration arguments and apply the requested revision."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default="head")
    parser.add_argument("--database-url")
    arguments = parser.parse_args()
    upgrade(arguments.database_url, arguments.revision)
    print(f"Database migrated to {arguments.revision}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
