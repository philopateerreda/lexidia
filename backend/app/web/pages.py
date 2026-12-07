"""Thin Jinja page routes for the implemented P1b shell."""

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from starlette.responses import Response

router = APIRouter(include_in_schema=False)
styleguide_router = APIRouter(include_in_schema=False)


def _render(request: Request, template: str, active_page: str) -> Response:
    return request.app.state.templates.TemplateResponse(
        request=request,
        name=template,
        context={"active_page": active_page},
    )


@router.get("/", include_in_schema=False)
def home() -> RedirectResponse:
    """Send the root URL to the first implemented learner workflow."""
    return RedirectResponse(url="/dictionary", status_code=307)


@router.get("/dictionary", include_in_schema=False)
def dictionary(request: Request) -> Response:
    """Render the live dictionary search page."""
    return _render(request, "pages/dictionary.html", "dictionary")


@router.get("/review", include_in_schema=False)
def review(request: Request) -> Response:
    """Render the keyboard-accessible FSRS review page."""
    return _render(request, "pages/review.html", "review")


@router.get("/words", include_in_schema=False)
def words(request: Request) -> Response:
    """Render searchable, paginated learner vocabulary."""
    return _render(request, "pages/words.html", "words")


@router.get("/chat", include_in_schema=False)
def chat(request: Request) -> Response:
    """Render persistent local chat sessions and tutor replies."""
    return _render(request, "pages/chat.html", "chat")


@router.get("/stories", include_in_schema=False)
def stories(request: Request) -> Response:
    """Render marked story generation and deck-word validation."""
    return _render(request, "pages/stories.html", "stories")


@router.get("/calibration", include_in_schema=False)
def calibration(request: Request) -> Response:
    """Render approximate vocabulary calibration passages and CEFR summary."""
    return _render(request, "pages/calibration.html", "calibration")


@router.get("/media", include_in_schema=False)
def media(request: Request) -> Response:
    """Render the subtitle and text importer page."""
    return _render(request, "pages/media.html", "media")


@router.get("/characters", include_in_schema=False)
def characters(request: Request) -> Response:
    """Render built-in and custom chat character personas."""
    return _render(request, "pages/characters.html", "characters")


@router.get("/faults", include_in_schema=False)
def faults(request: Request) -> Response:
    """Render silent chat fault analytics, milestones, and drills."""
    return _render(request, "pages/faults.html", "faults")


@router.get("/wordmap", include_in_schema=False)
def wordmap(request: Request) -> Response:
    """Render the interactive vector-backed lexical association map."""
    return _render(request, "pages/wordmap.html", "wordmap")


@router.get("/phonetics", include_in_schema=False)
def phonetics(request: Request) -> Response:
    """Render the IPA chart, pronunciation lookup, and minimal-pair drills page."""
    return _render(request, "pages/phonetics.html", "phonetics")


@styleguide_router.get("/dev/styleguide", include_in_schema=False)
def styleguide(request: Request) -> Response:
    """Render the design reference only when its router is enabled in dev mode."""
    return _render(request, "pages/styleguide.html", "styleguide")
