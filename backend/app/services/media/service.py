"""Media upload validation, UUID persistence, listing, word addition, and deletion."""

import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.constants import (
    ALLOWED_UPLOAD_EXTENSIONS,
    DEFAULT_USER_ID,
    MEDIA_KINDS,
)
from backend.app.core.database import write_transaction
from backend.app.core.errors import NotFoundError, ValidationFailed
from backend.app.models.dictionary import DictionaryEntry
from backend.app.models.media import MediaSource, MediaWord
from backend.app.models.word import UserWord
from backend.app.nlp.subtitles import parse_subtitle_or_text
from backend.app.schemas.media import (
    MediaAddWordsRequest,
    MediaAddWordsResponse,
    MediaListResponse,
    MediaSourceDetail,
    MediaSourceSummary,
    MediaSummary,
    MediaWordResponse,
)
from backend.app.services.flashcards.scheduler import new_card
from backend.app.services.media.scoring import score_media_vocabulary


def _owned_media(session: Session, media_id: int, user_id: int) -> MediaSource:
    media = session.scalar(
        select(MediaSource).where(MediaSource.id == media_id, MediaSource.user_id == user_id)
    )
    if media is None:
        raise NotFoundError("The imported media source does not exist.")
    return media


def _summary(media: MediaSource) -> MediaSourceSummary:
    return MediaSourceSummary(
        id=media.id,
        title=media.title,
        kind=media.kind,  # type: ignore[arg-type]
        original_filename=media.original_filename,
        encoding=media.encoding,
        word_count=media.word_count,
        extracted_words_count=len(media.words),
        summary=MediaSummary.model_validate(media.summary) if media.summary else None,
        created_at=media.created_at,
    )


def _detail(session: Session, media: MediaSource, user_id: int) -> MediaSourceDetail:
    lemmas = [word.lemma for word in media.words]
    in_deck = (
        set(
            session.scalars(
                select(UserWord.lemma).where(
                    UserWord.user_id == user_id, UserWord.lemma.in_(lemmas)
                )
            )
        )
        if lemmas
        else set()
    )
    return MediaSourceDetail(
        **_summary(media).model_dump(),
        words=[
            MediaWordResponse(
                id=word.id,
                lemma=word.lemma,
                pos=word.pos,
                count_in_media=word.count_in_media,
                zipf_score=word.zipf_score,
                cefr_level=word.cefr_level,
                score=word.score,
                context_sentence=word.context_sentence,
                definition=word.definition,
                rank=word.rank,
                in_deck=word.lemma in in_deck,
            )
            for word in media.words
        ],
    )


def _validate_upload(
    raw_bytes: bytes, filename: str, title: str, kind: str, max_upload_mb: int
) -> tuple[str, str, str, str]:
    safe_name = Path(filename or "").name.strip()
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise ValidationFailed("Only .srt and .txt files are supported.")
    max_bytes = max_upload_mb * 1024 * 1024
    if not raw_bytes:
        raise ValidationFailed("The uploaded file is empty.")
    if len(raw_bytes) > max_bytes:
        raise ValidationFailed(f"File exceeds the {max_upload_mb} MB upload limit.")
    normalized_kind = kind.strip().lower()
    if normalized_kind not in MEDIA_KINDS:
        raise ValidationFailed("Unsupported media kind.")
    resolved_title = title.strip()[:200] or Path(safe_name).stem[:200] or "Untitled import"
    return safe_name, ext, resolved_title, normalized_kind


def import_media_upload(
    session: Session,
    raw_bytes: bytes,
    filename: str,
    title: str,
    kind: str,
    data_dir: Path,
    max_upload_mb: int,
    user_id: int = DEFAULT_USER_ID,
) -> MediaSourceDetail:
    """Validate, store under a UUID filename, parse, score, and persist a media upload."""
    safe_name, ext, resolved_title, normalized_kind = _validate_upload(
        raw_bytes, filename, title, kind, max_upload_mb
    )
    parsed = parse_subtitle_or_text(raw_bytes, ext)
    if not parsed.text.strip():
        raise ValidationFailed("No readable text lines were found in the uploaded file.")
    uploads_dir = data_dir / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    stored_filename = f"{uuid.uuid4().hex}{ext}"
    (uploads_dir / stored_filename).write_bytes(raw_bytes)
    scored = score_media_vocabulary(session, parsed.text, user_id=user_id)
    session.rollback()
    with write_transaction(session):
        media = MediaSource(
            user_id=user_id,
            title=resolved_title,
            kind=normalized_kind,
            original_filename=safe_name,
            stored_filename=stored_filename,
            encoding=parsed.encoding,
            cleaned_text=parsed.text,
            word_count=len(parsed.text.split()),
        )
        session.add(media)
        session.flush()
        for item in scored:
            session.add(
                MediaWord(
                    media_source=media,
                    lemma=item.lemma,
                    pos=item.pos,
                    count_in_media=item.count_in_media,
                    zipf_score=item.zipf_score,
                    cefr_level=item.cefr_level,
                    score=item.score,
                    context_sentence=item.context_sentence,
                    definition=item.definition,
                    rank=item.rank,
                )
            )
        session.flush()
        session.refresh(media)
        return _detail(session, media, user_id)


def list_media_sources(session: Session, user_id: int = DEFAULT_USER_ID) -> MediaListResponse:
    """List owned media imports newest-first."""
    rows = session.scalars(
        select(MediaSource)
        .where(MediaSource.user_id == user_id)
        .order_by(MediaSource.created_at.desc(), MediaSource.id.desc())
    )
    return MediaListResponse(items=[_summary(item) for item in rows])


def get_media_source(
    session: Session, media_id: int, user_id: int = DEFAULT_USER_ID
) -> MediaSourceDetail:
    """Return one owned media source with scored candidate words and deck flags."""
    return _detail(session, _owned_media(session, media_id, user_id), user_id)


def _selected_media_words(media: MediaSource, payload: MediaAddWordsRequest) -> list[MediaWord]:
    by_id = {word.id: word for word in media.words}
    by_lemma = {word.lemma: word for word in media.words}
    chosen: list[MediaWord] = []
    seen: set[int] = set()
    for word_id in payload.word_ids:
        word = by_id.get(word_id)
        if word is not None and word.id not in seen:
            seen.add(word.id)
            chosen.append(word)
    for raw in payload.lemmas:
        word = by_lemma.get(raw.strip().lower())
        if word is not None and word.id not in seen:
            seen.add(word.id)
            chosen.append(word)
    return chosen


def add_media_words(
    session: Session,
    media_id: int,
    payload: MediaAddWordsRequest,
    user_id: int = DEFAULT_USER_ID,
) -> MediaAddWordsResponse:
    """Idempotently save chosen media words to user_words with source='srt'."""
    media = _owned_media(session, media_id, user_id)
    chosen = _selected_media_words(media, payload)
    if not chosen:
        raise ValidationFailed("Select at least one extracted word to add.")
    lemmas = [word.lemma for word in chosen]
    existing = set(
        session.scalars(
            select(UserWord.lemma).where(UserWord.user_id == user_id, UserWord.lemma.in_(lemmas))
        )
    )
    entries = {
        entry.headword_lower: entry
        for entry in session.scalars(
            select(DictionaryEntry).where(DictionaryEntry.headword_lower.in_(lemmas))
        )
    }
    session.rollback()
    added_lemmas: list[str] = []
    with write_transaction(session):
        for word in chosen:
            if word.lemma in existing:
                continue
            entry = entries.get(word.lemma)
            card = new_card()
            session.add(
                UserWord(
                    user_id=user_id,
                    lemma=word.lemma,
                    dictionary_entry_id=entry.id if entry else None,
                    pos=word.pos or (entry.pos if entry else None),
                    status="learning",
                    source="srt",
                    source_ref_id=media_id,
                    context_sentence=word.context_sentence,
                    fsrs_card=card.card_json,
                    due=card.due,
                    state=card.state,
                )
            )
            added_lemmas.append(word.lemma)
    return MediaAddWordsResponse(
        added=len(added_lemmas), skipped=len(chosen) - len(added_lemmas), lemmas=added_lemmas
    )


def delete_media_source(
    session: Session, media_id: int, data_dir: Path, user_id: int = DEFAULT_USER_ID
) -> None:
    """Delete one owned media source, cascading words and cleaning the stored upload."""
    media = _owned_media(session, media_id, user_id)
    stored_path = data_dir / "uploads" / media.stored_filename
    with write_transaction(session):
        session.delete(media)
    if stored_path.is_file():
        stored_path.unlink(missing_ok=True)
