"""Built-in and learner-created chat character persona model."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import UTCDateTime
from backend.app.models.base import Base
from backend.app.models.user import utc_now


class Character(Base):
    """Represent a seeded built-in or user-authored AI conversation persona."""

    __tablename__ = "characters"
    __table_args__ = (Index("ix_characters_user_builtin", "user_id", "is_builtin"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    slug: Mapped[str | None] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    profile: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)
