"""Media subtitle/text upload, inspection, word addition, and deletion routes."""

from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, Request, Response, UploadFile
from fastapi import status as http_status

from backend.app.core.deps import CurrentUserDep, SessionDep
from backend.app.schemas.media import (
    MediaAddWordsRequest,
    MediaAddWordsResponse,
    MediaListResponse,
    MediaSourceDetail,
)
from backend.app.services.media.service import (
    add_media_words,
    delete_media_source,
    get_media_source,
    import_media_upload,
    list_media_sources,
)
from backend.app.services.media.summary import summarize_media_source

router = APIRouter(prefix="/api/media", tags=["media"])


@router.post("", response_model=MediaSourceDetail, status_code=http_status.HTTP_201_CREATED)
def upload(
    session: SessionDep,
    user: CurrentUserDep,
    request: Request,
    file: Annotated[UploadFile, File()],
    title: Annotated[str, Form(max_length=200)] = "",
    kind: Annotated[Literal["film", "episode", "text", "article"], Form()] = "film",
) -> MediaSourceDetail:
    """Upload a .srt or .txt file and return top Krashen i+1 vocabulary candidates."""
    settings = request.app.state.settings
    limit_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    raw_bytes = file.file.read(limit_bytes + 1)
    return import_media_upload(
        session,
        raw_bytes,
        file.filename or "",
        title,
        kind,
        settings.DATA_DIR,
        settings.MAX_UPLOAD_MB,
        user.id,
    )


@router.get("", response_model=MediaListResponse)
def index(session: SessionDep, user: CurrentUserDep) -> MediaListResponse:
    """List owned media imports newest-first."""
    return list_media_sources(session, user.id)


@router.get("/{media_id}", response_model=MediaSourceDetail)
def detail(session: SessionDep, user: CurrentUserDep, media_id: int) -> MediaSourceDetail:
    """Return one owned media import with scored candidate words."""
    return get_media_source(session, media_id, user.id)


@router.post("/{media_id}/add-words", response_model=MediaAddWordsResponse)
def add_words(
    session: SessionDep,
    user: CurrentUserDep,
    media_id: int,
    payload: MediaAddWordsRequest,
) -> MediaAddWordsResponse:
    """Add chosen extracted media words to the learner's vocabulary spine."""
    return add_media_words(session, media_id, payload, user.id)


@router.post("/{media_id}/summarize", response_model=MediaSourceDetail)
def summarize(
    session: SessionDep,
    user: CurrentUserDep,
    request: Request,
    media_id: int,
) -> MediaSourceDetail:
    """Generate and persist a condensed smart-tier synopsis and theme summary."""
    return summarize_media_source(
        session,
        media_id,
        request.app.state.llm_service,
        request.app.state.settings.MEDIA_SUMMARY_WORD_BUDGET,
        user.id,
    )


@router.delete("/{media_id}", status_code=http_status.HTTP_204_NO_CONTENT)
def remove(session: SessionDep, user: CurrentUserDep, request: Request, media_id: int) -> Response:
    """Delete an owned media import and its stored upload."""
    delete_media_source(session, media_id, request.app.state.settings.DATA_DIR, user.id)
    return Response(status_code=http_status.HTTP_204_NO_CONTENT)
