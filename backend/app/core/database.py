"""Synchronous SQLAlchemy engine, UTC type, and SQLite write transactions."""

import random
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.types import DateTime, TypeDecorator

from backend.app.core.config import get_settings
from backend.app.core.constants import (
    SQLITE_BUSY_TIMEOUT_MS,
    WRITE_LOCK_RETRIES,
    WRITE_RETRY_BASE_DELAY_SECONDS,
    WRITE_RETRY_JITTER_SECONDS,
)


class UTCDateTime(TypeDecorator[datetime]):
    """Store naive UTC in SQLite and always return timezone-aware UTC values."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, _dialect: Any) -> datetime | None:
        """Convert aware datetimes to naive UTC for portable SQLite storage."""
        if value is None:
            return None
        if value.tzinfo is None:
            return value
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, _dialect: Any) -> datetime | None:
        """Attach UTC to stored naive values and normalize aware values to UTC."""
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


def _ensure_sqlite_parent(database_url: str) -> None:
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:":
        return
    Path(url.database).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


def _create_engine(database_url: str) -> Engine:
    _ensure_sqlite_parent(database_url)
    options: dict[str, Any] = {"pool_pre_ping": True}
    if make_url(database_url).get_backend_name() == "sqlite":
        options["connect_args"] = {"check_same_thread": False}
    new_engine = create_engine(database_url, **options)
    if make_url(database_url).get_backend_name() == "sqlite":
        event.listen(new_engine, "connect", _set_sqlite_pragmas)
    return new_engine


def _set_sqlite_pragmas(connection: sqlite3.Connection, _record: Any) -> None:
    cursor = connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute(f"PRAGMA busy_timeout={SQLITE_BUSY_TIMEOUT_MS}")
    cursor.close()


def configure_database(database_url: str) -> None:
    """Replace the process engine, primarily for isolated tests and app factories."""
    global engine, SessionLocal
    old_engine = engine
    engine = _create_engine(database_url)
    SessionLocal = sessionmaker(bind=engine, class_=Session, expire_on_commit=False)
    old_engine.dispose()


engine = _create_engine(get_settings().DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, class_=Session, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """Provide one request-scoped synchronous SQLAlchemy session."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def _is_lock_error(error: OperationalError) -> bool:
    original = str(error.orig).lower() if error.orig is not None else str(error).lower()
    return "database is locked" in original or "database table is locked" in original


def _begin_immediate(session: Session) -> None:
    for attempt in range(WRITE_LOCK_RETRIES + 1):
        try:
            session.execute(text("BEGIN IMMEDIATE"))
            return
        except OperationalError as error:
            if not _is_lock_error(error) or attempt == WRITE_LOCK_RETRIES:
                raise
            session.rollback()
            delay = WRITE_RETRY_BASE_DELAY_SECONDS * (2**attempt)
            time.sleep(delay + random.uniform(0, WRITE_RETRY_JITTER_SECONDS))


@contextmanager
def write_transaction(session: Session) -> Iterator[Session]:
    """Run a write in BEGIN IMMEDIATE with three jittered lock retries."""
    _begin_immediate(session)
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
