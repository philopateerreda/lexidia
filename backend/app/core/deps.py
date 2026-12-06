"""FastAPI dependencies for sessions and the single local user."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from backend.app.core.constants import DEFAULT_USER_ID
from backend.app.core.database import get_session
from backend.app.core.errors import NotFoundError
from backend.app.models.user import User


def get_current_user(session: Annotated[Session, Depends(get_session)]) -> User:
    """Return local user ID 1 or report that database initialization is incomplete."""
    user = session.get(User, DEFAULT_USER_ID)
    if user is None:
        raise NotFoundError("The default local user has not been initialized.")
    return user


SessionDep = Annotated[Session, Depends(get_session)]
CurrentUserDep = Annotated[User, Depends(get_current_user)]
