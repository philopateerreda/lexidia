"""Idempotent single-user database bootstrap."""

from sqlalchemy.orm import Session

from backend.app.core.constants import DEFAULT_USER_ID, DEFAULT_USERNAME
from backend.app.core.database import write_transaction
from backend.app.models.user import User


def ensure_default_user(session: Session) -> User:
    """Create or return local user ID 1 using a retried immediate transaction."""
    with write_transaction(session):
        user = session.get(User, DEFAULT_USER_ID)
        if user is None:
            user = User(id=DEFAULT_USER_ID, username=DEFAULT_USERNAME)
            session.add(user)
            session.flush()
    return user
