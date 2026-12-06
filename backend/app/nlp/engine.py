"""Thread-safe, process-wide spaCy language-model singleton."""

from threading import Lock

import spacy
from spacy.language import Language

from backend.app.core.config import get_settings

_lock = Lock()
_nlp: Language | None = None


def get_nlp() -> Language:
    """Load the configured spaCy model once and return the shared pipeline."""
    global _nlp
    if _nlp is not None:
        return _nlp
    with _lock:
        if _nlp is None:
            model_name = get_settings().SPACY_MODEL
            try:
                _nlp = spacy.load(model_name)
            except OSError as error:
                message = (
                    f"spaCy model '{model_name}' is unavailable. "
                    "Run 'python scripts/setup_nlp_data.py' and retry."
                )
                raise RuntimeError(message) from error
    return _nlp


def preload_nlp() -> Language:
    """Eagerly initialize spaCy during application startup."""
    return get_nlp()


def is_nlp_loaded() -> bool:
    """Report whether this process has initialized the shared spaCy pipeline."""
    return _nlp is not None
