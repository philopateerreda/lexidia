"""Smart-tier synonym contrast and mental scene vocabulary insights."""

from pathlib import Path

import nltk
from nltk.corpus import wordnet as wn
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.core.config import PROJECT_ROOT
from backend.app.llm.service import LLMService
from backend.app.models.dictionary import DictionaryEntry
from backend.app.schemas.insights import (
    ContrastEntry,
    WordContrastResponse,
    WordSceneResponse,
)
from backend.app.services.dictionary.search import normalize_lookup_word


class _ContrastLLMOutput(BaseModel):
    summary: str
    entries: list[ContrastEntry] = Field(min_length=1)


class _SceneLLMOutput(BaseModel):
    scene_title: str
    scene: str
    visualization_prompts: list[str] = Field(min_length=1)
    anchor_sentence: str


def _ensure_nltk_path(data_dir: Path) -> None:
    for candidate in (
        data_dir / "cache" / "nltk_data",
        PROJECT_ROOT / "data" / "cache" / "nltk_data",
    ):
        nltk_path = str(candidate)
        if candidate.is_dir() and nltk_path not in nltk.data.path:
            nltk.data.path.insert(0, nltk_path)


def _wordnet_synonyms(lemma: str, data_dir: Path, limit: int = 4) -> list[str]:
    _ensure_nltk_path(data_dir)
    synonyms: list[str] = []
    seen = {lemma.lower()}
    try:
        synsets = wn.synsets(lemma.replace(" ", "_"))
    except LookupError:
        return []
    for synset in synsets:
        for name in synset.lemma_names():
            candidate = name.replace("_", " ").lower().strip()
            if not candidate or candidate in seen:
                continue
            seen.add(candidate)
            synonyms.append(candidate)
            if len(synonyms) >= limit:
                return synonyms
    return synonyms


def _entry_details(
    session: Session, lemma: str
) -> tuple[str | None, str | None, str | None, list[str]]:
    entries = list(
        session.scalars(
            select(DictionaryEntry)
            .where(DictionaryEntry.headword_lower == lemma)
            .order_by(desc(DictionaryEntry.zipf_score), DictionaryEntry.id)
            .limit(5)
        )
    )
    if not entries:
        return None, None, None, []
    first = entries[0]
    collocations: list[str] = []
    for entry in entries:
        for item in entry.collocations or []:
            if item not in collocations:
                collocations.append(item)
    return first.pos, first.definition, first.example_sentence, collocations[:8]


def contrast_word(
    session: Session,
    word: str,
    compare_with: str | None,
    llm_service: LLMService,
    data_dir: Path,
) -> WordContrastResponse:
    """Contrast a lemma against a learner-picked alternative or WordNet synonyms."""
    lemma, _surface = normalize_lookup_word(word)
    _pos, definition, _example, collocations = _entry_details(session, lemma)
    synonyms = _wordnet_synonyms(lemma, data_dir)
    custom = compare_with.strip() if compare_with and compare_with.strip() else ""
    compared = [
        item for item in dict.fromkeys([custom, *synonyms]) if item and item.lower() != lemma
    ]
    result = llm_service.complete_json(
        "word_contrast",
        _ContrastLLMOutput,
        tier="smart",
        lemma=lemma,
        definition=definition or "",
        collocations=collocations,
        synonyms=synonyms,
        compare_with=custom,
    )
    return WordContrastResponse(
        lemma=lemma,
        compared_with=compared,
        summary=result.summary,
        entries=result.entries,
    )


def mental_scene(session: Session, word: str, llm_service: LLMService) -> WordSceneResponse:
    """Generate a vivid sensory mental scene and visualization prompts for one word."""
    lemma, _surface = normalize_lookup_word(word)
    pos, definition, example, _collocations = _entry_details(session, lemma)
    result = llm_service.complete_json(
        "word_scene",
        _SceneLLMOutput,
        tier="smart",
        lemma=lemma,
        pos=pos or "",
        definition=definition or "",
        example_sentence=example or "",
    )
    return WordSceneResponse(
        lemma=lemma,
        scene_title=result.scene_title,
        scene=result.scene,
        visualization_prompts=result.visualization_prompts,
        anchor_sentence=result.anchor_sentence,
    )
