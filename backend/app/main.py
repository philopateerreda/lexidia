"""FastAPI application factory, lifespan, mounts, and P1b route registration."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

import backend.app.core.database as database
from backend.app.api.routes.calibration import router as calibration_router
from backend.app.api.routes.characters import router as characters_router
from backend.app.api.routes.chat import router as chat_router
from backend.app.api.routes.dictionary import router as dictionary_router
from backend.app.api.routes.faults import router as faults_router
from backend.app.api.routes.health import router as health_router
from backend.app.api.routes.images import router as images_router
from backend.app.api.routes.media import router as media_router
from backend.app.api.routes.phonetics import router as phonetics_router
from backend.app.api.routes.review import router as review_router
from backend.app.api.routes.stories import router as stories_router
from backend.app.api.routes.wordmap import router as wordmap_router
from backend.app.api.routes.words import router as words_router
from backend.app.core.config import PROJECT_ROOT, Settings, get_settings
from backend.app.core.constants import APP_VERSION
from backend.app.core.errors import register_exception_handlers
from backend.app.core.logging import configure_logging
from backend.app.llm.providers.base import LLMProvider
from backend.app.llm.providers.factory import create_llm_provider
from backend.app.llm.service import LLMService
from backend.app.nlp.engine import is_nlp_loaded, preload_nlp
from backend.app.services.characters.service import ensure_builtin_characters
from backend.app.services.images.providers import create_image_provider
from backend.app.services.system.bootstrap import ensure_default_user
from backend.app.web.pages import router as web_router
from backend.app.web.pages import styleguide_router


@asynccontextmanager
async def _lifespan(application: FastAPI) -> AsyncIterator[None]:
    settings: Settings = application.state.settings
    settings.ensure_data_directories()
    with database.SessionLocal() as session:
        ensure_default_user(session)
        ensure_builtin_characters(session, settings.DATA_DIR)
    if not settings.NLP_LAZY_LOAD:
        preload_nlp()
    application.state.spacy_model_loaded = is_nlp_loaded()
    yield
    database.engine.dispose()


def _frontend_directories() -> tuple[Path, Path]:
    frontend = PROJECT_ROOT / "frontend"
    static = frontend / "static"
    templates = frontend / "templates"
    static.mkdir(parents=True, exist_ok=True)
    templates.mkdir(parents=True, exist_ok=True)
    return static, templates


def create_app(settings: Settings | None = None, provider: LLMProvider | None = None) -> FastAPI:
    """Build an isolated configured FastAPI application with P1b capabilities."""
    active_settings = settings or get_settings()
    configure_logging()
    database.configure_database(active_settings.DATABASE_URL)
    application = FastAPI(
        title="Lexidia",
        version=APP_VERSION,
        lifespan=_lifespan,
    )
    application.state.settings = active_settings
    application.state.llm_service = LLMService(
        provider or create_llm_provider(active_settings), active_settings
    )
    application.state.image_provider = create_image_provider(active_settings)
    application.state.spacy_model_loaded = is_nlp_loaded()
    static_dir, template_dir = _frontend_directories()
    application.state.templates = Jinja2Templates(directory=str(template_dir))
    application.state.templates.env.globals.update(
        app_version=APP_VERSION,
        llm_provider=active_settings.LLM_PROVIDER,
        image_provider=active_settings.IMAGE_PROVIDER,
        youglish_enabled=active_settings.YOUGLISH_ENABLED,
        env=active_settings.ENV,
    )
    application.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
    application.include_router(health_router)
    application.include_router(dictionary_router)
    application.include_router(words_router)
    application.include_router(review_router)
    application.include_router(chat_router)
    application.include_router(stories_router)
    application.include_router(calibration_router)
    application.include_router(media_router)
    application.include_router(characters_router)
    application.include_router(images_router)
    application.include_router(faults_router)
    application.include_router(wordmap_router)
    application.include_router(phonetics_router)
    application.include_router(web_router)
    if active_settings.ENV == "dev":
        application.include_router(styleguide_router)
    register_exception_handlers(application)
    return application


app = create_app()
