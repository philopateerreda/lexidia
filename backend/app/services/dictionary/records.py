"""Normalized records and counters shared by dictionary importers."""

import json
import re
from dataclasses import dataclass, field

from backend.app.core.constants import CEFR_LEVELS
from backend.app.nlp.frequency import zipf_frequency


@dataclass(slots=True)
class DictionaryRecord:
    """Contain one source definition before database deduplication."""

    headword: str
    definition: str
    source: str
    pos: str | None = None
    ipa: str | None = None
    cefr_level: str | None = None
    zipf_score: float | None = None
    example_sentence: str | None = None
    collocations: list[str] | None = None

    def normalized(self) -> "DictionaryRecord | None":
        """Trim values, normalize the dedup key, and fill a real Zipf score."""
        headword = " ".join(self.headword.split()).strip()
        definition = " ".join(self.definition.split()).strip()
        if not headword or not definition or len(headword) > 255:
            return None
        level = clean_optional(self.cefr_level)
        level = level.upper() if level else None
        if level not in CEFR_LEVELS:
            level = None
        return DictionaryRecord(
            headword=headword,
            definition=definition,
            source=clean_optional(self.source) or "unknown",
            pos=clean_optional(self.pos),
            ipa=clean_optional(self.ipa),
            cefr_level=level,
            zipf_score=self.zipf_score if self.zipf_score is not None else zipf_frequency(headword),
            example_sentence=clean_optional(self.example_sentence),
            collocations=clean_collocations(self.collocations),
        )


@dataclass(slots=True)
class ImportStats:
    """Report observed, accepted, duplicate, malformed, and enrichment rows."""

    seen: int = 0
    inserted: int = 0
    duplicates: int = 0
    malformed: int = 0
    filtered: int = 0
    updated: int = 0
    batches: int = 0
    source_counts: dict[str, int] = field(default_factory=dict)


def clean_optional(value: object) -> str | None:
    """Convert a scalar source value to trimmed text or null."""
    if value is None:
        return None
    text = " ".join(str(value).split()).strip()
    return text or None


def clean_collocations(value: list[str] | str | None) -> list[str] | None:
    """Normalize JSON, delimited, or list-valued collocations."""
    if isinstance(value, list):
        items = value
    else:
        text = clean_optional(value)
        if not text:
            return None
        if text.startswith("["):
            try:
                decoded = json.loads(text)
                items = decoded if isinstance(decoded, list) else [text]
            except json.JSONDecodeError:
                items = [text]
        else:
            items = re.split(r"\s*[;|]\s*", text)
    cleaned = list(dict.fromkeys(filter(None, (clean_optional(item) for item in items))))
    return cleaned or None
