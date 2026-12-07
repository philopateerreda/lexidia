"""Cached loader for curated phonetics seed datasets."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from backend.app.core.config import PROJECT_ROOT

_DEFAULT_PHONETICS_DIR = PROJECT_ROOT / "data" / "seeds" / "phonetics"


def _resolve_seed_file(data_dir: Path | None, filename: str) -> Path:
    if data_dir is not None:
        candidate = data_dir / "seeds" / "phonetics" / filename
        if candidate.is_file():
            return candidate
    return _DEFAULT_PHONETICS_DIR / filename


@lru_cache(maxsize=12)
def _read_json(path_str: str) -> dict[str, Any]:
    return dict(json.loads(Path(path_str).read_text(encoding="utf-8")))


def load_arpabet_inventory(data_dir: Path | None = None) -> list[dict[str, str]]:
    """Load General American ARPABET-to-IPA symbol definitions."""
    data = _read_json(str(_resolve_seed_file(data_dir, "arpabet_ipa.json").resolve()))
    return list(data.get("symbols", []))


def load_simple_symbols(data_dir: Path | None = None) -> dict[str, dict[str, str]]:
    """Load IPA -> simplified respelling metadata keyed by IPA string."""
    data = _read_json(str(_resolve_seed_file(data_dir, "simple_symbols.json").resolve()))
    return {str(item["ipa"]): dict(item) for item in data.get("symbols", [])}


def load_minimal_pairs(data_dir: Path | None = None) -> list[dict[str, str]]:
    """Load curated contrast-grouped minimal pairs."""
    data = _read_json(str(_resolve_seed_file(data_dir, "minimal_pairs.json").resolve()))
    return list(data.get("pairs", []))
