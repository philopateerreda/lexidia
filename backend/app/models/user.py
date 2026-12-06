"""Single local user persistence model."""

from datetime import UTC, datetime

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import UTCDateTime
from backend.app.models.base import Base


def utc_now() -> datetime:
    """Return an aware UTC timestamp suitable for ORM defaults."""
    return datetime.now(UTC)


class User(Base):
    """Represent the local user; authentication is intentionally absent."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)
