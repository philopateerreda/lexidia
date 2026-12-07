"""Shared, non-secret application tunables."""

from enum import StrEnum
from typing import Final


class ErrorCategory(StrEnum):
    """Fixed P4a learner error categories tracked across chat analytics and drills."""

    PREPOSITION = "preposition"
    ARTICLE = "article"
    VERB_TENSE = "verb_tense"
    SUBJECT_VERB_AGREEMENT = "subject_verb_agreement"
    WORD_CHOICE = "word_choice"
    COLLOCATION = "collocation"
    WORD_ORDER = "word_order"
    PLURAL_COUNTABLE = "plural_countable"
    SPELLING = "spelling"
    REGISTER = "register"
    OTHER = "other"


ERROR_CATEGORY_VALUES: Final = tuple(category.value for category in ErrorCategory)
MILESTONE_MIN_OCCURRENCES: Final = 3
MILESTONE_CLEAN_MESSAGES: Final = 15
FAULT_MIN_MESSAGE_CHARS: Final = 12
FAULT_MIN_MESSAGE_WORDS: Final = 3
MASTERY_PENALTY_FACTOR: Final = 0.75
WORDMAP_MAX_NODES: Final = 60
WORDMAP_VECTOR_DICT_LIMIT: Final = 15_000

APP_VERSION: Final = "0.1.0"
DEFAULT_USER_ID: Final = 1
DEFAULT_USERNAME: Final = "local"
SQLITE_BUSY_TIMEOUT_MS: Final = 30_000
WRITE_LOCK_RETRIES: Final = 3
WRITE_RETRY_BASE_DELAY_SECONDS: Final = 0.05
WRITE_RETRY_JITTER_SECONDS: Final = 0.05
MIN_WORD_LENGTH: Final = 3
META_MIN_MESSAGE_WORDS: Final = 4
FREQUENCY_LANGUAGE: Final = "en"
IMPORT_CHUNK_SIZE: Final = 500
KAIKKI_MIN_ZIPF: Final = 2.0
STARTER_WORD_COUNT: Final = 2_000
STARTER_CANDIDATE_LIMIT: Final = 30_000
DEFAULT_WORDS_PAGE_SIZE: Final = 25
MAX_WORDS_PAGE_SIZE: Final = 100
MAX_SEARCH_RESULTS: Final = 30
MEDIA_TOP_WORDS: Final = 30
MEDIA_KINDS: Final = frozenset({"film", "episode", "text", "article"})
ALLOWED_UPLOAD_EXTENSIONS: Final = frozenset({".srt", ".txt"})
CEFR_LEVELS: Final = ("A1", "A2", "B1", "B2", "C1", "C2")
WORD_STATUSES: Final = frozenset({"learning", "known", "ignored"})
WORD_SOURCES: Final = frozenset({"chat", "story", "calibration", "srt", "manual"})
EXCLUDED_ENTITY_LABELS: Final = frozenset({"PERSON", "GPE", "ORG", "LOC", "NORP", "FAC"})
EXCLUDED_POS: Final = frozenset({"PROPN", "NUM", "INTJ", "X", "SYM"})
QUOTE_TRANSLATION: Final = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201a": "'",
        "\u201b": "'",
        "\u2032": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u201e": '"',
        "\u201f": '"',
        "\u2033": '"',
    }
)
