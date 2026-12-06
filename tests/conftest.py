"""Shared offline settings and HTTP client fixtures."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import backend.app.core.database as database
from backend.app.core.config import Settings
from backend.app.main import create_app
from backend.app.services.system.bootstrap import ensure_default_user
from scripts.migrate import upgrade


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Return isolated mock-provider settings with lazy local NLP loading."""
    data_dir = tmp_path / "data"
    database_path = tmp_path / "test.db"
    return Settings(
        _env_file=None,
        ENV="test",
        DATA_DIR=data_dir,
        DATABASE_URL=f"sqlite:///{database_path.as_posix()}",
        LLM_PROVIDER="mock",
        NLP_LAZY_LOAD=True,
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    """Run a migrated application lifespan with no external service calls."""
    upgrade(settings.DATABASE_URL)
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def db_session(settings: Settings) -> Iterator[object]:
    """Yield a migrated synchronous session bound to the isolated test database."""
    upgrade(settings.DATABASE_URL)
    database.configure_database(settings.DATABASE_URL)
    with database.SessionLocal() as session:
        ensure_default_user(session)
        yield session
    database.engine.dispose()
