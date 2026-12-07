"""Word illustration caching, prompt building, selection, and safe file reads."""

import hashlib
import uuid
from pathlib import Path

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.core.config import Settings
from backend.app.core.constants import DEFAULT_USER_ID
from backend.app.core.database import write_transaction
from backend.app.core.errors import NotFoundError, ValidationFailed
from backend.app.models.dictionary import DictionaryEntry
from backend.app.models.image import WordImage
from backend.app.models.word import UserWord
from backend.app.schemas.images import (
    WordImageGenerateResponse,
    WordImageResponse,
    WordImagesResponse,
)
from backend.app.services.dictionary.search import normalize_lookup_word
from backend.app.services.images.providers import ImageProvider


def default_image_prompt(lemma: str, definition: str | None) -> str:
    """Build a concise educational illustration prompt from a lemma and definition."""
    cleaned = (definition or "").strip()
    if cleaned:
        prompt = f"Minimalist educational illustration depicting '{lemma}': {cleaned}"
    else:
        prompt = f"Minimalist educational illustration depicting the English word '{lemma}'."
    return prompt[:600]


def _images_dir(settings: Settings) -> Path:
    directory = settings.DATA_DIR / "cache" / "images"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _primary_definition(session: Session, lemma: str) -> str | None:
    return session.scalar(
        select(DictionaryEntry.definition)
        .where(DictionaryEntry.headword_lower == lemma)
        .order_by(desc(DictionaryEntry.zipf_score), DictionaryEntry.id)
        .limit(1)
    )


def _find_user_word(session: Session, lemma: str, user_id: int) -> UserWord | None:
    return session.scalar(
        select(UserWord).where(UserWord.user_id == user_id, UserWord.lemma == lemma)
    )


def _image_response(record: WordImage) -> WordImageResponse:
    return WordImageResponse(
        id=record.id,
        lemma=record.lemma,
        prompt=record.prompt,
        provider=record.provider,
        content_type=record.content_type,
        url=f"/api/images/{record.id}/file",
        created_at=record.created_at,
    )


def _prompt_hash(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def _resolve_prompt(session: Session, lemma: str, prompt: str | None) -> str:
    if prompt is not None:
        cleaned = " ".join(prompt.split()).strip()
        if not cleaned:
            raise ValidationFailed("Image prompt cannot be empty.")
        return cleaned[:600]
    return default_image_prompt(lemma, _primary_definition(session, lemma))


def get_word_images(
    session: Session,
    settings: Settings,
    word: str,
    user_id: int = DEFAULT_USER_ID,
) -> WordImagesResponse:
    """Return cached illustrations, default prompt, provider mode, and selection."""
    lemma, _surface = normalize_lookup_word(word)
    default_prompt = default_image_prompt(lemma, _primary_definition(session, lemma))
    user_word = _find_user_word(session, lemma, user_id)
    rows = session.scalars(
        select(WordImage)
        .where(WordImage.lemma == lemma)
        .order_by(WordImage.created_at.desc(), WordImage.id.desc())
    )
    return WordImagesResponse(
        lemma=lemma,
        default_prompt=default_prompt,
        chosen_image_id=user_word.chosen_image_id if user_word else None,
        provider=settings.IMAGE_PROVIDER,
        items=[_image_response(row) for row in rows],
    )


def generate_word_image(
    session: Session,
    settings: Settings,
    provider: ImageProvider,
    word: str,
    prompt: str | None = None,
    user_id: int = DEFAULT_USER_ID,
) -> WordImageGenerateResponse:
    """Generate and UUID-cache a word illustration, reusing identical prompt hashes."""
    lemma, _surface = normalize_lookup_word(word)
    resolved_prompt = _resolve_prompt(session, lemma, prompt)
    digest = _prompt_hash(resolved_prompt)
    images_dir = _images_dir(settings)
    existing = session.scalar(
        select(WordImage).where(WordImage.lemma == lemma, WordImage.prompt_hash == digest)
    )
    if existing and (images_dir / Path(existing.filename).name).is_file():
        chosen_id = _assign_chosen_image(session, lemma, existing.id, user_id)
        return WordImageGenerateResponse(
            image=_image_response(existing), cached=True, chosen_image_id=chosen_id
        )
    generated = provider.generate(resolved_prompt, lemma=lemma)
    filename = f"{uuid.uuid4().hex}.{generated.extension}"
    (images_dir / filename).write_bytes(generated.content)
    record = _save_generated_record(
        session, existing, lemma, resolved_prompt, digest, filename, generated
    )
    chosen_id = _assign_chosen_image(session, lemma, record.id, user_id)
    return WordImageGenerateResponse(
        image=_image_response(record), cached=False, chosen_image_id=chosen_id
    )


def _save_generated_record(
    session: Session,
    existing: WordImage | None,
    lemma: str,
    prompt: str,
    digest: str,
    filename: str,
    generated: object,
) -> WordImage:
    provider_name = str(getattr(generated, "provider", "placeholder"))
    content_type = str(getattr(generated, "content_type", "image/svg+xml"))
    with write_transaction(session):
        if existing is not None:
            existing.filename = filename
            existing.provider = provider_name
            existing.content_type = content_type
            return existing
        record = WordImage(
            lemma=lemma,
            prompt=prompt,
            prompt_hash=digest,
            provider=provider_name,
            filename=filename,
            content_type=content_type,
        )
        session.add(record)
        session.flush()
        return record


def _assign_chosen_image(session: Session, lemma: str, image_id: int, user_id: int) -> int | None:
    user_word = _find_user_word(session, lemma, user_id)
    if user_word is None:
        return None
    if user_word.chosen_image_id != image_id:
        with write_transaction(session):
            user_word.chosen_image_id = image_id
    return image_id


def select_word_image(
    session: Session,
    settings: Settings,
    word: str,
    image_id: int,
    user_id: int = DEFAULT_USER_ID,
) -> WordImagesResponse:
    """Persist one cached image as the learner's chosen visual for a saved word."""
    lemma, _surface = normalize_lookup_word(word)
    image = session.get(WordImage, image_id)
    if image is None or image.lemma != lemma:
        raise NotFoundError("The requested image does not exist for this word.")
    user_word = _find_user_word(session, lemma, user_id)
    if user_word is None:
        raise NotFoundError("Save this word to your deck before choosing an image.")
    with write_transaction(session):
        user_word.chosen_image_id = image.id
    return get_word_images(session, settings, lemma, user_id)


def read_cached_image(
    session: Session,
    settings: Settings,
    image_id: int,
) -> tuple[bytes, str]:
    """Read one cached image byte payload safely from the image cache directory."""
    record = session.get(WordImage, image_id)
    if record is None:
        raise NotFoundError("The requested image was not found.")
    base_dir = _images_dir(settings).resolve()
    target = (base_dir / Path(record.filename).name).resolve()
    if target.parent != base_dir or not target.is_file():
        raise NotFoundError("The cached image file is missing.")
    return target.read_bytes(), record.content_type
