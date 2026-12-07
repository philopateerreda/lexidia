"""Seeded and optional CEFR-leveled passage loading and spaCy tokenization."""

import csv
import json
from dataclasses import dataclass
from pathlib import Path

from spacy.tokens import Doc, Token

from backend.app.core.config import PROJECT_ROOT
from backend.app.core.constants import (
    CEFR_LEVELS,
    EXCLUDED_ENTITY_LABELS,
    EXCLUDED_POS,
    MIN_WORD_LENGTH,
)
from backend.app.core.errors import NotFoundError, ValidationFailed
from backend.app.nlp.engine import get_nlp
from backend.app.nlp.frequency import zipf_frequency
from backend.app.nlp.text_cleaning import clean_text

_DEFAULT_SEED_FILE = PROJECT_ROOT / "data" / "seeds" / "calibration_passages.json"


@dataclass(frozen=True, slots=True)
class SeedPassage:
    """Represent one clean reading passage used for vocabulary calibration."""

    id: str
    title: str
    level_band: str
    text: str


@dataclass(frozen=True, slots=True)
class AnalyzedPassageToken:
    """Represent one token from spaCy analysis with optional calibration lemma."""

    text: str
    whitespace: str
    lemma: str | None
    is_selectable: bool
    zipf_score: float | None


def load_calibration_passages(data_dir: Path) -> list[SeedPassage]:
    """Load seeded calibration passages, falling back to committed repository seeds."""
    seed_path = data_dir / "seeds" / "calibration_passages.json"
    if not seed_path.is_file():
        seed_path = _DEFAULT_SEED_FILE
    if not seed_path.is_file():
        raise NotFoundError("Calibration seed passages are missing.")
    raw = json.loads(seed_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list) or not raw:
        raise ValidationFailed("Calibration seed passages must be a non-empty list.")
    return [
        SeedPassage(
            id=str(item["id"]).strip(),
            title=str(item["title"]).strip(),
            level_band=str(item["level_band"]).strip(),
            text=clean_text(str(item["text"])),
        )
        for item in raw
    ]


def _pick_column(fieldnames: list[str], candidates: tuple[str, ...]) -> str | None:
    lowered = {name.strip().lower(): name for name in fieldnames}
    return next((lowered[item] for item in candidates if item in lowered), None)


def import_calibration_texts_csv(path: Path, limit: int = 12) -> list[SeedPassage]:
    """Read an optional CEFR-labelled texts CSV (e.g. Kaggle dataset) safely."""
    if not path.is_file():
        raise NotFoundError(f"Calibration text file not found: {path.name}")
    passages: list[SeedPassage] = []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValidationFailed("The calibration CSV file has no header row.")
        text_col = _pick_column(reader.fieldnames, ("text", "passage", "content"))
        cefr_col = _pick_column(reader.fieldnames, ("label", "cefr", "cefr_level", "level"))
        if text_col is None or cefr_col is None:
            raise ValidationFailed("Calibration CSV requires text and label/cefr columns.")
        for index, row in enumerate(reader, start=1):
            text = clean_text(row.get(text_col) or "")
            level = (row.get(cefr_col) or "").strip().upper()
            if not text or level not in CEFR_LEVELS:
                continue
            passages.append(
                SeedPassage(
                    id=f"imported-{index}",
                    title=f"Imported {level} Passage {index}",
                    level_band=level,
                    text=text,
                )
            )
            if len(passages) >= limit:
                break
    return passages


def _excluded_indices(doc: Doc) -> set[int]:
    return {
        index
        for entity in doc.ents
        if entity.label_ in EXCLUDED_ENTITY_LABELS
        for index in range(entity.start, entity.end)
    }


def _eligible_lemma(token: Token, excluded: set[int]) -> str | None:
    if (
        token.i in excluded
        or token.pos_ in EXCLUDED_POS
        or token.is_stop
        or token.is_punct
        or token.is_space
        or token.like_num
        or not token.is_alpha
        or len(token.text) < MIN_WORD_LENGTH
    ):
        return None
    lemma = token.lemma_.lower().strip()
    if not lemma.isalpha() or len(lemma) < MIN_WORD_LENGTH:
        return None
    return lemma


def tokenize_passage(text: str) -> tuple[list[AnalyzedPassageToken], dict[str, str]]:
    """Tokenize one passage into selectable word tokens and first lemma contexts."""
    doc = get_nlp()(clean_text(text))
    excluded = _excluded_indices(doc)
    tokens: list[AnalyzedPassageToken] = []
    contexts: dict[str, str] = {}
    for token in doc:
        lemma = _eligible_lemma(token, excluded)
        zipf = round(zipf_frequency(lemma), 2) if lemma else None
        if lemma and lemma not in contexts:
            contexts[lemma] = clean_text(token.sent.text)
        tokens.append(
            AnalyzedPassageToken(
                text=token.text,
                whitespace=token.whitespace_,
                lemma=lemma,
                is_selectable=lemma is not None,
                zipf_score=zipf,
            )
        )
    return tokens, contexts
