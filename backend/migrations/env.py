"""Alembic online/offline environment using Lexidia metadata and batch rendering."""

from alembic import context
from sqlalchemy import engine_from_config, pool

from backend.app.core.config import get_settings
from backend.app.models.base import Base
from backend.app.models.character import Character
from backend.app.models.chat import ChatMessage, ChatSession
from backend.app.models.dictionary import DictionaryEntry
from backend.app.models.faults import ErrorCategoryStat, ErrorLog, Milestone
from backend.app.models.image import WordImage
from backend.app.models.media import MediaSource, MediaWord
from backend.app.models.user import User
from backend.app.models.word import ReviewLog, UserWord

config = context.config
target_metadata = Base.metadata
_MODELS = (
    User,
    DictionaryEntry,
    UserWord,
    ReviewLog,
    Character,
    ChatSession,
    ChatMessage,
    MediaSource,
    MediaWord,
    WordImage,
    ErrorLog,
    ErrorCategoryStat,
    Milestone,
)


def run_migrations_offline() -> None:
    """Render migrations without a live database connection."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url", get_settings().DATABASE_URL),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations through a synchronous SQLAlchemy engine."""
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = config.get_main_option(
        "sqlalchemy.url", get_settings().DATABASE_URL
    )
    connectable = engine_from_config(section, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
