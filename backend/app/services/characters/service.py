"""Built-in character seeding and custom learner persona CRUD."""

import json
from pathlib import Path

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.app.core.config import PROJECT_ROOT
from backend.app.core.constants import DEFAULT_USER_ID
from backend.app.core.database import write_transaction
from backend.app.core.errors import ConflictError, NotFoundError
from backend.app.models.character import Character
from backend.app.schemas.character import (
    CharacterCreateRequest,
    CharacterListResponse,
    CharacterProfile,
    CharacterResponse,
    CharacterUpdateRequest,
)

_DEFAULT_SEED_FILE = PROJECT_ROOT / "data" / "seeds" / "characters.json"


def _character_response(character: Character) -> CharacterResponse:
    return CharacterResponse(
        id=character.id,
        name=character.name,
        is_builtin=character.is_builtin,
        profile=CharacterProfile.model_validate(character.profile),
        created_at=character.created_at,
    )


def ensure_builtin_characters(session: Session, data_dir: Path | None = None) -> None:
    """Idempotently seed the three built-in characters from JSON."""
    seed_path = (
        data_dir / "seeds" / "characters.json" if data_dir is not None else _DEFAULT_SEED_FILE
    )
    if not seed_path.is_file():
        seed_path = _DEFAULT_SEED_FILE
    if not seed_path.is_file():
        return
    entries = json.loads(seed_path.read_text(encoding="utf-8"))
    with write_transaction(session):
        existing_slugs = set(
            session.scalars(select(Character.slug).where(Character.slug.is_not(None)))
        )
        for item in entries:
            slug = str(item["slug"]).strip()
            if slug in existing_slugs:
                continue
            profile = CharacterProfile.model_validate(item["profile"]).model_dump()
            session.add(
                Character(
                    user_id=None,
                    slug=slug,
                    name=str(item["name"]).strip(),
                    is_builtin=True,
                    profile=profile,
                )
            )


def get_accessible_character(
    session: Session, character_id: int, user_id: int = DEFAULT_USER_ID
) -> Character:
    """Return a built-in or user-owned character or raise NotFoundError."""
    character = session.scalar(
        select(Character).where(
            Character.id == character_id,
            or_(Character.is_builtin.is_(True), Character.user_id == user_id),
        )
    )
    if character is None:
        raise NotFoundError("The requested character does not exist.")
    return character


def list_characters(
    session: Session, data_dir: Path | None = None, user_id: int = DEFAULT_USER_ID
) -> CharacterListResponse:
    """List built-in characters first, followed by custom learner characters."""
    ensure_builtin_characters(session, data_dir)
    rows = session.scalars(
        select(Character)
        .where(or_(Character.is_builtin.is_(True), Character.user_id == user_id))
        .order_by(Character.is_builtin.desc(), Character.id.asc())
    )
    return CharacterListResponse(items=[_character_response(row) for row in rows])


def create_character(
    session: Session, payload: CharacterCreateRequest, user_id: int = DEFAULT_USER_ID
) -> CharacterResponse:
    """Create a custom character validated by CharacterProfile."""
    with write_transaction(session):
        character = Character(
            user_id=user_id,
            slug=None,
            name=payload.name.strip(),
            is_builtin=False,
            profile=payload.profile.model_dump(),
        )
        session.add(character)
        session.flush()
        return _character_response(character)


def update_character(
    session: Session,
    character_id: int,
    payload: CharacterUpdateRequest,
    user_id: int = DEFAULT_USER_ID,
) -> CharacterResponse:
    """Update a custom character while protecting seeded built-in personas."""
    with write_transaction(session):
        character = get_accessible_character(session, character_id, user_id)
        if character.is_builtin:
            raise ConflictError("Built-in characters cannot be modified.")
        character.name = payload.name.strip()
        character.profile = payload.profile.model_dump()
        session.flush()
        return _character_response(character)


def delete_character(session: Session, character_id: int, user_id: int = DEFAULT_USER_ID) -> None:
    """Delete a custom character; reject attempts to delete built-in personas."""
    with write_transaction(session):
        character = get_accessible_character(session, character_id, user_id)
        if character.is_builtin:
            raise ConflictError("Built-in characters cannot be deleted.")
        session.delete(character)
