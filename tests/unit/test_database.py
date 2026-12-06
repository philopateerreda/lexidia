"""SQLite pragma, UTC conversion, and write-retry tests."""

from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

import backend.app.core.database as database
from backend.app.models.user import User
from backend.app.services.system.bootstrap import ensure_default_user


def test_sqlite_pragmas_and_thread_setting(tmp_path: Path) -> None:
    """Each SQLite connection receives all four required pragmas."""
    path = tmp_path / "pragma.db"
    database.configure_database(f"sqlite:///{path.as_posix()}")
    with database.engine.connect() as connection:
        values = {
            name: connection.execute(text(f"PRAGMA {name}")).scalar_one()
            for name in ("journal_mode", "foreign_keys", "synchronous", "busy_timeout")
        }
    assert values == {
        "journal_mode": "wal",
        "foreign_keys": 1,
        "synchronous": 1,
        "busy_timeout": 30000,
    }
    connect_args = database.engine.dialect.create_connect_args(database.engine.url)[1]
    assert connect_args["check_same_thread"] is False


def test_utc_datetime_round_trip(tmp_path: Path) -> None:
    """Offsets are stored as naive UTC and returned as aware UTC."""
    database.configure_database(f"sqlite:///{(tmp_path / 'utc.db').as_posix()}")
    from backend.app.models.base import Base

    Base.metadata.create_all(database.engine)
    original = datetime(2026, 12, 6, 12, 0, tzinfo=timezone(timedelta(hours=2)))
    with database.SessionLocal() as session, database.write_transaction(session):
        session.add(User(id=1, username="clock", created_at=original))
    with database.SessionLocal() as session:
        stored = session.get(User, 1).created_at
        raw = session.execute(text("SELECT created_at FROM users")).scalar_one()
    assert stored == original
    assert stored.tzinfo == UTC
    assert "+" not in raw


def test_default_user_bootstrap_is_idempotent(tmp_path: Path) -> None:
    """Repeated bootstrap returns user 1 without duplicate writes."""
    database.configure_database(f"sqlite:///{(tmp_path / 'user.db').as_posix()}")
    from backend.app.models.base import Base

    Base.metadata.create_all(database.engine)
    with database.SessionLocal() as session:
        first = ensure_default_user(session)
        second = ensure_default_user(session)
        assert first.id == second.id == 1
        assert session.query(User).count() == 1


def test_write_transaction_retries_locked_begin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A fresh session retries BEGIN IMMEDIATE three times with jitter as needed."""
    database.configure_database(f"sqlite:///{(tmp_path / 'retry.db').as_posix()}")
    session = database.SessionLocal()
    original_execute = session.execute
    attempts = 0
    sleeps: list[float] = []

    def locked_twice(*args: object, **kwargs: object) -> object:
        nonlocal attempts
        attempts += 1
        if attempts <= 2:
            raise OperationalError("BEGIN IMMEDIATE", {}, Exception("database is locked"))
        return original_execute(*args, **kwargs)

    monkeypatch.setattr(session, "execute", locked_twice)
    monkeypatch.setattr(database.time, "sleep", sleeps.append)
    monkeypatch.setattr(database.random, "uniform", lambda start, end: end)
    try:
        with database.write_transaction(session):
            pass
    finally:
        session.close()
    assert attempts == 3
    assert len(sleeps) == 2
    assert sleeps[1] > sleeps[0]


def test_write_transaction_raises_after_three_retries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Persistent lock errors surface after the initial attempt plus three retries."""
    database.configure_database(f"sqlite:///{(tmp_path / 'locked.db').as_posix()}")
    session = Session(bind=database.engine)
    attempts = 0

    def always_locked(*args: object, **kwargs: object) -> object:
        nonlocal attempts
        attempts += 1
        raise OperationalError("BEGIN IMMEDIATE", {}, Exception("database is locked"))

    monkeypatch.setattr(session, "execute", always_locked)
    monkeypatch.setattr(database.time, "sleep", lambda delay: None)
    try:
        with pytest.raises(OperationalError), database.write_transaction(session):
            pass
    finally:
        session.close()
    assert attempts == 4
