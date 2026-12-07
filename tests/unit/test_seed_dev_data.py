"""Tests for the idempotent development demo seeder script."""

from pathlib import Path

from sqlalchemy import func, select

import backend.app.core.database as database
from backend.app.core.config import Settings
from backend.app.models.character import Character
from backend.app.models.chat import ChatSession
from backend.app.models.faults import ErrorLog, Milestone
from backend.app.models.media import MediaSource
from backend.app.models.word import UserWord
from backend.app.services.dictionary.starter import build_starter_dictionary
from scripts.migrate import upgrade
from scripts.seed_dev_data import seed_demo_data


def test_seed_dev_data_populates_fresh_db_idempotently(tmp_path: Path) -> None:
    """Running starter build plus seed_dev_data works cleanly on a fresh SQLite DB twice."""
    db_path = tmp_path / "fresh_seed.db"
    data_dir = tmp_path / "data"
    settings = Settings(
        ENV="test",
        DATABASE_URL=f"sqlite:///{db_path.as_posix()}",
        DATA_DIR=data_dir,
        NLP_LAZY_LOAD=True,
    )
    settings.ensure_data_directories()
    upgrade(settings.DATABASE_URL)
    database.configure_database(settings.DATABASE_URL)
    try:
        with database.SessionLocal() as session:
            build_starter_dictionary(session, data_dir, True)
    finally:
        database.engine.dispose()

    first = seed_demo_data(settings)
    assert first["words_added"] == 6
    assert first["chat_seeded"] is True
    assert first["media_seeded"] is True
    assert first["faults_seeded"] is True

    second = seed_demo_data(settings)
    assert second == {
        "words_added": 0,
        "chat_seeded": False,
        "media_seeded": False,
        "faults_seeded": False,
    }

    database.configure_database(settings.DATABASE_URL)
    try:
        with database.SessionLocal() as session:
            assert session.scalar(select(func.count()).select_from(UserWord)) == 6
            assert session.scalar(select(func.count()).select_from(ChatSession)) == 1
            assert session.scalar(select(func.count()).select_from(MediaSource)) == 1
            assert session.scalar(select(func.count()).select_from(ErrorLog)) == 3
            assert session.scalar(select(func.count()).select_from(Milestone)) == 1
            assert session.scalar(select(func.count()).select_from(Character)) == 3
    finally:
        database.engine.dispose()
