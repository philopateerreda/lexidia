"""Shared, non-secret application tunables."""

from typing import Final

APP_VERSION: Final = "0.1.0"
DEFAULT_USER_ID: Final = 1
DEFAULT_USERNAME: Final = "local"
SQLITE_BUSY_TIMEOUT_MS: Final = 30_000
WRITE_LOCK_RETRIES: Final = 3
WRITE_RETRY_BASE_DELAY_SECONDS: Final = 0.05
WRITE_RETRY_JITTER_SECONDS: Final = 0.05
MIN_WORD_LENGTH: Final = 3
FREQUENCY_LANGUAGE: Final = "en"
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
