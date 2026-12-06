"""Migrate the local database and launch Lexidia through Uvicorn."""

import argparse

if __package__:
    from scripts._bootstrap import reexecute_in_venv
else:
    from _bootstrap import reexecute_in_venv

reexecute_in_venv()

import uvicorn  # noqa: E402

from backend.app.core.config import get_settings  # noqa: E402
from scripts.migrate import upgrade  # noqa: E402


def main() -> int:
    """Run migrations before starting the synchronous local development server."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host")
    parser.add_argument("--port", type=int)
    parser.add_argument("--reload", action=argparse.BooleanOptionalAction, default=None)
    arguments = parser.parse_args()
    settings = get_settings()
    upgrade(settings.DATABASE_URL)
    reload_enabled = arguments.reload if arguments.reload is not None else settings.ENV == "dev"
    uvicorn.run(
        "backend.app.main:app",
        host=arguments.host or settings.HOST,
        port=arguments.port or settings.PORT,
        reload=reload_enabled,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
