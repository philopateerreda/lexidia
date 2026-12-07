"""Single local user persistence model."""

from datetime import UTC, datetime

from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import UTCDateTime
from backend.app.models.base import Base


def utc_now() -> datetime:
    """Return an aware UTC timestamp suitable for ORM defaults."""
    return datetime.now(UTC)


class User(Base):
    """Represent the local user; authentication is intentionally absent."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "cefr_estimate IS NULL OR cefr_estimate IN ('A1', 'A2', 'B1', 'B2', 'C1', 'C2')",
            name="ck_user_cefr_estimate",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    cefr_estimate: Mapped[str | None] = mapped_column(String(2))
    calibrated_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)
