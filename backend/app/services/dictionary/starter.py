"""Build a useful offline starter dictionary from real installed lexical data."""

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import cmudict
import nltk
from nltk.corpus import wordnet as wn
from sqlalchemy.orm import Session
from wordfreq import top_n_list

from backend.app.core.config import PROJECT_ROOT
from backend.app.core.constants import (
    FREQUENCY_LANGUAGE,
    STARTER_CANDIDATE_LIMIT,
    STARTER_WORD_COUNT,
)
from backend.app.nlp.frequency import zipf_frequency
from backend.app.nlp.pronunciation import ipa_for_word
from backend.app.services.dictionary.importer import detect_format, import_dictionary
from backend.app.services.dictionary.records import DictionaryRecord, ImportStats
from backend.app.services.dictionary.storage import (
    dictionary_count,
    rebuild_fts,
    write_dictionary_records,
)

STARTER_SOURCE = "wordnet-starter-cefr-approximate"
_POS_NAMES = {"n": "noun", "v": "verb", "a": "adjective", "s": "adjective", "r": "adverb"}


@dataclass(slots=True)
class StarterBuildResult:
    """Summarize raw imports and deterministic offline fallback generation."""

    raw_files: int = 0
    starter_inserted: int = 0
    total_entries: int = 0


def approximate_cefr(zipf_score: float) -> str:
    """Map Zipf bands to explicitly approximate starter CEFR labels."""
    if zipf_score >= 5.5:
        return "A1"
    if zipf_score >= 5.0:
        return "A2"
    if zipf_score >= 4.4:
        return "B1"
    if zipf_score >= 3.8:
        return "B2"
    if zipf_score >= 3.1:
        return "C1"
    return "C2"


def _ensure_nltk_path(data_dir: Path | None) -> None:
    candidates = [PROJECT_ROOT / "data" / "cache" / "nltk_data"]
    if data_dir is not None:
        candidates.insert(0, data_dir / "cache" / "nltk_data")
    for path in candidates:
        if path.exists() and str(path) not in nltk.data.path:
            nltk.data.path.insert(0, str(path))


def iter_starter_records(limit: int = STARTER_WORD_COUNT) -> Iterator[DictionaryRecord]:
    """Select frequent WordNet lemmas with cmudict pronunciations and real glosses."""
    _ensure_nltk_path(None)
    pronunciations = cmudict.dict()
    wordnet_lemmas = set(wn.all_lemma_names())
    emitted = 0
    candidates = top_n_list(FREQUENCY_LANGUAGE, STARTER_CANDIDATE_LIMIT)
    for candidate in candidates:
        word = candidate.strip().lower()
        if emitted >= limit:
            break
        if not word.isalpha() or len(word) < 2 or word not in pronunciations:
            continue
        if word not in wordnet_lemmas:
            continue
        synsets = wn.synsets(word)
        if not synsets:
            continue
        synset = synsets[0]
        definition = synset.definition().strip()
        if not definition:
            continue
        frequency = zipf_frequency(word)
        examples = synset.examples()
        yield DictionaryRecord(
            headword=word,
            definition=definition,
            source=STARTER_SOURCE,
            pos=_POS_NAMES.get(synset.pos(), synset.pos()),
            ipa=ipa_for_word(word),
            cefr_level=approximate_cefr(frequency),
            zipf_score=frequency,
            example_sentence=examples[0] if examples else None,
        )
        emitted += 1


def _raw_files(data_dir: Path) -> list[Path]:
    raw = data_dir / "raw"
    if not raw.exists():
        return []
    return sorted(
        path
        for path in raw.iterdir()
        if path.is_file() and path.name.lower().endswith((".csv", ".jsonl", ".jsonl.gz"))
    )


def build_starter_dictionary(
    session: Session, data_dir: Path, force_starter: bool = False
) -> StarterBuildResult:
    """Import actual raw files, or generate the real local-data fallback when absent."""
    result = StarterBuildResult()
    nltk.data.path.insert(0, str(data_dir / "cache" / "nltk_data"))
    files = _raw_files(data_dir)
    for path in files:
        selected = detect_format(path)
        if selected != "cefr":
            import_dictionary(session, path, selected)
            result.raw_files += 1
    for path in files:
        if detect_format(path) == "cefr":
            import_dictionary(session, path, "cefr")
    if not files or force_starter:
        stats = ImportStats(seen=STARTER_WORD_COUNT)
        records = iter_starter_records()
        write_dictionary_records(session, records, stats)
        rebuild_fts(session)
        result.starter_inserted = stats.inserted
    result.total_entries = dictionary_count(session)
    return result
