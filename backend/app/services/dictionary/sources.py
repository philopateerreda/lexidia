"""Streaming Oxford, Kaikki, generic CSV, and OPTED source adapters."""

import csv
import gzip
import json
from collections.abc import Iterator
from pathlib import Path
from typing import TextIO

from backend.app.core.errors import ValidationFailed
from backend.app.nlp.frequency import zipf_frequency
from backend.app.services.dictionary.records import DictionaryRecord, ImportStats, clean_optional

_WORD = ("headword", "word", "lemma", "term", "entry", "vocabulary", "title")
_DEFINITION = ("definition", "definitions", "meaning", "gloss", "description", "explanation")
_POS = ("pos", "part_of_speech", "wordtype", "type", "category")
_IPA = ("ipa", "pronunciation", "phonetic", "phonetic_transcription")
_CEFR = ("cefr_level", "cefr", "level")
_EXAMPLE = ("example_sentence", "example", "examples", "sentence")
_COLLOCATIONS = ("collocations", "collocation", "common_collocations")


def _header_key(value: str) -> str:
    return "_".join(value.strip().lower().replace("-", " ").split()).replace(" ", "_")


def _value(row: dict[str, str], names: tuple[str, ...]) -> str | None:
    normalized = {_header_key(key): value for key, value in row.items() if key}
    return next(
        (clean_optional(normalized.get(name)) for name in names if normalized.get(name)), None
    )


def _open_csv(path: Path) -> TextIO:
    try:
        return path.open("r", encoding="utf-8-sig", newline="")
    except OSError as error:
        raise ValidationFailed(f"Cannot open dictionary file: {path.name}") from error


def csv_fields(path: Path) -> list[str]:
    """Read normalized CSV headers without loading the dataset."""
    with _open_csv(path) as handle:
        reader = csv.reader(handle)
        try:
            return [_header_key(field) for field in next(reader)]
        except StopIteration as error:
            raise ValidationFailed("The CSV file is empty.") from error


def iter_csv_records(path: Path, source: str, stats: ImportStats) -> Iterator[DictionaryRecord]:
    """Auto-detect common Oxford, generic Kaggle, and OPTED CSV columns."""
    with _open_csv(path) as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValidationFailed("The CSV file has no header row.")
        for row in reader:
            stats.seen += 1
            word = _value(row, _WORD)
            definition = _value(row, _DEFINITION)
            if not word or not definition:
                stats.malformed += 1
                continue
            record = DictionaryRecord(
                headword=word,
                definition=definition,
                source=source,
                pos=_value(row, _POS),
                ipa=_value(row, _IPA),
                cefr_level=_value(row, _CEFR),
                example_sentence=_value(row, _EXAMPLE),
                collocations=_value(row, _COLLOCATIONS),
            ).normalized()
            if record is None:
                stats.malformed += 1
            else:
                yield record


def iter_csv_pairs(path: Path, value_names: tuple[str, ...]) -> Iterator[tuple[str, str]]:
    """Yield trimmed headword/value pairs for CEFR or IPA enrichment CSVs."""
    with _open_csv(path) as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValidationFailed("The enrichment CSV has no header row.")
        for row in reader:
            word = _value(row, _WORD)
            value = _value(row, value_names)
            if word and value:
                yield word.lower(), value


def _open_jsonl(path: Path) -> TextIO:
    try:
        if path.name.lower().endswith(".gz"):
            return gzip.open(path, "rt", encoding="utf-8")
        return path.open("r", encoding="utf-8")
    except OSError as error:
        raise ValidationFailed(f"Cannot open Kaikki file: {path.name}") from error


def _kaikki_definition(senses: object) -> tuple[str | None, str | None]:
    if not isinstance(senses, list) or not senses:
        return None, None
    sense = senses[0]
    if not isinstance(sense, dict):
        return None, None
    glosses = sense.get("glosses")
    definition = "; ".join(glosses) if isinstance(glosses, list) else clean_optional(glosses)
    examples = sense.get("examples")
    example = None
    if isinstance(examples, list) and examples and isinstance(examples[0], dict):
        example = clean_optional(examples[0].get("text"))
    return clean_optional(definition), example


def _kaikki_ipa(sounds: object) -> str | None:
    if isinstance(sounds, list):
        return next(
            (
                clean_optional(sound.get("ipa"))
                for sound in sounds
                if isinstance(sound, dict) and sound.get("ipa")
            ),
            None,
        )
    return None


def iter_kaikki_records(
    path: Path, stats: ImportStats, minimum_zipf: float
) -> Iterator[DictionaryRecord]:
    """Stream English Kaikki JSONL/JSONL.GZ and discard low-frequency entries."""
    with _open_jsonl(path) as handle:
        for line in handle:
            stats.seen += 1
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                stats.malformed += 1
                continue
            if not isinstance(item, dict):
                stats.malformed += 1
                continue
            word = clean_optional(item.get("word"))
            language = clean_optional(item.get("lang_code")) or clean_optional(item.get("lang"))
            if word and (
                (language and language.lower() not in {"en", "eng", "english"})
                or zipf_frequency(word) < minimum_zipf
            ):
                stats.filtered += 1
                continue
            record = _kaikki_record(item, minimum_zipf)
            if record is None:
                stats.malformed += 1
            else:
                yield record


def _kaikki_record(item: dict[str, object], minimum_zipf: float) -> DictionaryRecord | None:
    word = clean_optional(item.get("word"))
    language = clean_optional(item.get("lang_code")) or clean_optional(item.get("lang"))
    if not word or (language and language.lower() not in {"en", "eng", "english"}):
        return None
    frequency = zipf_frequency(word)
    if frequency < minimum_zipf:
        return None
    definition, example = _kaikki_definition(item.get("senses"))
    if not definition:
        return None
    return DictionaryRecord(
        headword=word,
        definition=definition,
        source="kaikki",
        pos=clean_optional(item.get("pos")),
        ipa=_kaikki_ipa(item.get("sounds")),
        zipf_score=frequency,
        example_sentence=example,
    ).normalized()
