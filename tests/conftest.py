"""Shared offline settings and HTTP client fixtures."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app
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
