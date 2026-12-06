"""Conservative text normalization shared by NLP entry points."""

import html
import re

from backend.app.core.constants import QUOTE_TRANSLATION

_WHITESPACE = re.compile(r"\s+")
_ZERO_WIDTH = re.compile(r"[\u200b-\u200d\ufeff]")


def normalize_quotes(text: str) -> str:
    """Normalize common typographic quotation marks to straight ASCII quotes."""
    return text.translate(QUOTE_TRANSLATION)


def clean_text(text: str) -> str:
    """Decode entities, normalize quotes, remove zero-width marks, and fold whitespace."""
    unescaped = html.unescape(text)
    without_zero_width = _ZERO_WIDTH.sub("", unescaped)
    return _WHITESPACE.sub(" ", normalize_quotes(without_zero_width)).strip()
