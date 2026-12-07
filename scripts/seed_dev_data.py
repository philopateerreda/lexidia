"""Populate clearly labeled demo data (deck, chat, public-domain text, faults) idempotently."""

import argparse
from pathlib import Path

from sqlalchemy import func, select

if __package__:
    from scripts._bootstrap import reexecute_in_venv
else:
    from _bootstrap import reexecute_in_venv

reexecute_in_venv()

import backend.app.core.database as database  # noqa: E402
from backend.app.core.config import Settings, get_settings  # noqa: E402
from backend.app.core.constants import DEFAULT_USER_ID  # noqa: E402
from backend.app.core.database import write_transaction  # noqa: E402
from backend.app.models.character import Character  # noqa: E402
from backend.app.models.chat import ChatMessage, ChatSession  # noqa: E402
from backend.app.models.dictionary import DictionaryEntry  # noqa: E402
from backend.app.models.faults import ErrorCategoryStat, ErrorLog, Milestone  # noqa: E402
from backend.app.models.media import MediaSource  # noqa: E402
from backend.app.models.user import utc_now  # noqa: E402
from backend.app.models.word import UserWord  # noqa: E402
from backend.app.nlp.frequency import zipf_frequency  # noqa: E402
from backend.app.nlp.pronunciation import ipa_for_word  # noqa: E402
from backend.app.schemas.dictionary import WordAddRequest  # noqa: E402
from backend.app.services.characters.service import ensure_builtin_characters  # noqa: E402
from backend.app.services.dictionary.records import DictionaryRecord  # noqa: E402
from backend.app.services.dictionary.starter import STARTER_SOURCE  # noqa: E402
from backend.app.services.dictionary.storage import rebuild_fts, write_dictionary_records  # noqa: E402
from backend.app.services.flashcards.deck import add_word  # noqa: E402
from backend.app.services.media.service import import_media_upload  # noqa: E402
from backend.app.services.system.bootstrap import ensure_default_user  # noqa: E402
from scripts.migrate import upgrade  # noqa: E402

_DEMO_WORDS: tuple[tuple[str, str, bool, float, str], ...] = (
    (
        "resilient",
        "learning",
        True,
        0.5,
        "Even in rough weather, a resilient crew stays calm and resourceful.",
    ),
    (
        "clarify",
        "learning",
        True,
        0.25,
        "Please clarify your main point before wrapping up the meeting.",
    ),
    (
        "adaptable",
        "learning",
        True,
        0.75,
        "Adaptable learners turn everyday conversations into steady practice.",
    ),
    (
        "depend",
        "learning",
        False,
        0.25,
        "Good teammates depend on clear, timely feedback.",
    ),
    (
        "pragmatic",
        "learning",
        False,
        0.5,
        "A pragmatic approach focuses on steps you can test right away.",
    ),
    (
        "harbor",
        "known",
        False,
        1.0,
        "The small boat finally reached the shelter of the quiet harbor.",
    ),
)

_DEMO_MEDIA_TITLE = "[Demo] The Open Boat (Public Domain Excerpt)"
_DEMO_MEDIA_TEXT = (
    "None of them knew the color of the sky.\n"
    "Their eyes glanced level, and were fastened upon the waves that swept toward them.\n"
    "The horizon narrowed and widened, and dipped and rose across the steady swell.\n"
    "Every resilient rower listened to the calm cadence of the oars beside the harbor.\n"
)


def _ensure_demo_dictionary_entries(session: database.Session) -> None:
    import nltk
    from nltk.corpus import wordnet as wn

    nltk_dir = Path(__file__).resolve().parents[1] / "data" / "cache" / "nltk_data"
    if nltk_dir.exists() and str(nltk_dir) not in nltk.data.path:
        nltk.data.path.insert(0, str(nltk_dir))
    records: list[DictionaryRecord] = []
    for lemma, _st, _tg, _mw, sentence in _DEMO_WORDS:
        exists = session.scalar(
            select(DictionaryEntry.id).where(DictionaryEntry.headword_lower == lemma).limit(1)
        )
        if exists is not None:
            continue
        try:
            synsets = wn.synsets(lemma)
        except LookupError:
            synsets = []
        if not synsets:
            continue
        syn = synsets[0]
        records.append(
            DictionaryRecord(
                headword=lemma,
                definition=syn.definition(),
                source=STARTER_SOURCE,
                pos={"n": "noun", "v": "verb", "a": "adjective", "s": "adjective"}.get(
                    syn.pos(), "word"
                ),
                ipa=ipa_for_word(lemma),
                cefr_level="B2",
                zipf_score=zipf_frequency(lemma),
                example_sentence=syn.examples()[0] if syn.examples() else sentence,
                collocations=[],
            )
        )
    if records:
        if session.in_transaction():
            session.rollback()
        write_dictionary_records(session, records)
        rebuild_fts(session)


def _seed_words(session: database.Session) -> int:
    _ensure_demo_dictionary_entries(session)
    inserted = 0
    for lemma, status_val, is_target, mastery, sentence in _DEMO_WORDS:
        existing = session.scalar(
            select(UserWord).where(UserWord.user_id == DEFAULT_USER_ID, UserWord.lemma == lemma)
        )
        entry_id = session.scalar(
            select(DictionaryEntry.id)
            .where(DictionaryEntry.headword_lower == lemma)
            .order_by(DictionaryEntry.id.asc())
            .limit(1)
        )
        if existing is not None:
            if existing.dictionary_entry_id is None and entry_id is not None:
                if session.in_transaction():
                    session.rollback()
                with write_transaction(session):
                    row = session.get(UserWord, existing.id)
                    if row is not None:
                        row.dictionary_entry_id = entry_id
            continue
        entry_id = session.scalar(
            select(DictionaryEntry.id).where(DictionaryEntry.headword_lower == lemma).limit(1)
        )
        add_word(
            session,
            WordAddRequest(
                lemma=lemma,
                dictionary_entry_id=entry_id,
                source="manual",
                context_sentence=sentence,
            ),
            DEFAULT_USER_ID,
        )
        result_id = session.scalar(
            select(UserWord.id).where(UserWord.user_id == DEFAULT_USER_ID, UserWord.lemma == lemma)
        )
        if session.in_transaction():
            session.rollback()
        with write_transaction(session):
            word = session.get(UserWord, result_id) if result_id else None
            if word is not None:
                word.status = status_val
                if status_val == "known":
                    word.due = None
                word.is_target = is_target
                word.mastery_weight = mastery
        inserted += 1
    return inserted


def _seed_demo_chat(session: database.Session) -> bool:
    existing = session.scalar(
        select(ChatSession).where(
            ChatSession.user_id == DEFAULT_USER_ID,
            ChatSession.title == "[Demo] Harbor Practice",
        )
    )
    if existing is not None:
        return False
    maya = session.scalar(select(Character).where(Character.slug == "maya"))
    maya_id = maya.id if maya else None
    if session.in_transaction():
        session.rollback()
    with write_transaction(session):
        chat = ChatSession(
            user_id=DEFAULT_USER_ID,
            title="[Demo] Harbor Practice",
            mode="free",
            character_id=maya_id,
        )
        session.add(chat)
        session.flush()
        session.add(
            ChatMessage(
                session_id=chat.id,
                role="user",
                content="I want to stay resilient and explain pragmatic plans more clearly.",
                meta={"demo_data": True},
            )
        )
        session.add(
            ChatMessage(
                session_id=chat.id,
                role="assistant",
                content=(
                    "[Demo] Great start! Notice how **resilient** and **pragmatic** anchor "
                    "your goal clearly. Try adding one concrete example next."
                ),
                meta={"demo_data": True, "used_targets": ["resilient", "pragmatic"]},
            )
        )
    return True


def _seed_demo_media(session: database.Session, data_dir: Path, max_upload_mb: int) -> bool:
    existing = session.scalar(
        select(MediaSource).where(
            MediaSource.user_id == DEFAULT_USER_ID,
            MediaSource.title == _DEMO_MEDIA_TITLE,
        )
    )
    if existing is not None:
        return False
    imported = import_media_upload(
        session=session,
        data_dir=data_dir,
        filename="open_boat_demo.txt",
        raw_bytes=_DEMO_MEDIA_TEXT.encode("utf-8"),
        title=_DEMO_MEDIA_TITLE,
        kind="text",
        max_upload_mb=max_upload_mb,
        user_id=DEFAULT_USER_ID,
    )
    if session.in_transaction():
        session.rollback()
    with write_transaction(session):
        source = session.get(MediaSource, imported.id)
        if source is not None:
            source.summary = {
                "synopsis": (
                    "[Demo] Four sailors watch changing swells along an uncertain horizon."
                ),
                "themes": ["resilience", "calm focus", "nature"],
                "tone": "tense yet steady",
                "key_characters": ["Captain", "Oiler"],
            }
    return True


def _seed_demo_faults(session: database.Session) -> bool:
    existing = session.scalar(
        select(func.count()).select_from(ErrorLog).where(ErrorLog.user_id == DEFAULT_USER_ID)
    )
    if existing:
        return False
    now = utc_now()
    sample_logs = (
        (
            "preposition",
            "depend of",
            "depend on",
            "Use 'depend on' rather than 'depend of'.",
            "We always depend of clear schedules.",
            "depend",
        ),
        (
            "collocation",
            "do a mistake",
            "make a mistake",
            "Natural English pairs 'make' with 'mistake'.",
            "Anyone can do a mistake during practice.",
            None,
        ),
        (
            "article",
            "an university",
            "a university",
            "Use 'a' before words starting with a /j/ consonant sound.",
            "She visited an university near the harbor.",
            None,
        ),
    )
    if session.in_transaction():
        session.rollback()
    with write_transaction(session):
        for cat, wrong, right, note, sentence, lemma in sample_logs:
            session.add(
                ErrorLog(
                    user_id=DEFAULT_USER_ID,
                    category=cat,
                    original_span=wrong,
                    correction=right,
                    explanation=note,
                    source_sentence=sentence,
                    related_lemma=lemma,
                    created_at=now,
                )
            )
            session.add(
                ErrorCategoryStat(
                    user_id=DEFAULT_USER_ID,
                    category=cat,
                    occurrences=1,
                    clean_streak=2,
                    last_error_at=now,
                    updated_at=now,
                )
            )
        session.add(
            ErrorCategoryStat(
                user_id=DEFAULT_USER_ID,
                category="verb_tense",
                occurrences=3,
                clean_streak=15,
                last_error_at=now,
                updated_at=now,
            )
        )
        session.add(
            Milestone(
                user_id=DEFAULT_USER_ID,
                category="verb_tense",
                title="[Demo] Verb tense mastered",
                description=(
                    "15 clean chat messages without verb tense errors after 3 occurrences."
                ),
                occurrences_before=3,
                clean_streak=15,
                achieved_at=now,
            )
        )
    return True


def seed_demo_data(settings: Settings) -> dict[str, int | bool]:
    """Seed clearly labeled idempotent demo deck, chat, media, and fault records."""
    settings.ensure_data_directories()
    upgrade(settings.DATABASE_URL)
    database.configure_database(settings.DATABASE_URL)
    try:
        with database.SessionLocal() as session:
            ensure_default_user(session)
            ensure_builtin_characters(session, settings.DATA_DIR)
            words = _seed_words(session)
            chat = _seed_demo_chat(session)
            media = _seed_demo_media(session, settings.DATA_DIR, settings.MAX_UPLOAD_MB)
            faults = _seed_demo_faults(session)
    finally:
        database.engine.dispose()
    return {
        "words_added": words,
        "chat_seeded": chat,
        "media_seeded": media,
        "faults_seeded": faults,
    }


def main() -> int:
    """Populate clearly labeled demo data into the configured local database."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", default=None)
    parser.add_argument("--data-dir", default=None)
    arguments = parser.parse_args()
    base = get_settings()
    updates: dict[str, object] = {}
    if arguments.database_url:
        updates["DATABASE_URL"] = arguments.database_url
    if arguments.data_dir:
        updates["DATA_DIR"] = Path(arguments.data_dir)
    active = base.model_copy(update=updates)
    summary = seed_demo_data(active)
    print(f"Demo data ready: {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
