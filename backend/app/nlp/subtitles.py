"""Defensive decoding, SRT/TXT extraction, cue cleaning, and sentence rejoining."""

import re
from dataclasses import dataclass

import pysrt

from backend.app.nlp.text_cleaning import clean_text

_TIMESTAMP_RE = re.compile(
    r"^\s*\d{1,2}:\d{2}:\d{2}[,.]\d{2,3}\s*-->\s*\d{1,2}:\d{2}:\d{2}[,.]\d{2,3}.*$"
)
_INDEX_RE = re.compile(r"^\s*\d+\s*$")
_ASS_TAG_RE = re.compile(r"\{\\?[^}]+\}")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_BRACKET_CUE_RE = re.compile(r"\[[^\]]*\]|\([^)]*\)")
_MUSIC_RE = re.compile(r"[♪♫]+")
_SPEAKER_RE = re.compile(r"^\s*(?:-\s*)?[A-Z][A-Z0-9\s.'-]{1,28}:\s*")
_DIALOGUE_DASH_RE = re.compile(r"^\s*-\s+")
_SENTENCE_END_RE = re.compile(r'[.!?…]["\')\]]*$')


@dataclass(frozen=True, slots=True)
class ParsedSubtitleResult:
    """Contain cleaned subtitle/text prose, detected encoding, and parser metadata."""

    text: str
    encoding: str
    cue_count: int
    used_fallback: bool


def decode_text_bytes(raw: bytes) -> tuple[str, str]:
    """Decode UTF-8-SIG, UTF-8, or Latin-1 defensively and report chosen encoding."""
    if raw.startswith(b"\xef\xbb\xbf"):
        try:
            return raw.decode("utf-8-sig"), "utf-8-sig"
        except UnicodeDecodeError:
            pass
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return raw.decode("latin-1"), "latin-1"


def _clean_cue_line(line: str) -> str:
    text = _ASS_TAG_RE.sub(" ", line)
    text = _HTML_TAG_RE.sub(" ", text)
    text = _MUSIC_RE.sub(" ", text)
    text = _BRACKET_CUE_RE.sub(" ", text)
    text = _SPEAKER_RE.sub("", text)
    text = _DIALOGUE_DASH_RE.sub("", text)
    return clean_text(text)


def _merge_and_dedupe_lines(raw_lines: list[str]) -> str:
    cleaned_lines: list[str] = []
    prev_lower = ""
    for raw in raw_lines:
        line = _clean_cue_line(raw)
        if not line:
            continue
        lowered = line.lower()
        if lowered == prev_lower:
            continue
        prev_lower = lowered
        cleaned_lines.append(line)
    if not cleaned_lines:
        return ""
    merged: list[str] = [cleaned_lines[0]]
    for line in cleaned_lines[1:]:
        if _SENTENCE_END_RE.search(merged[-1]):
            merged.append(line)
        else:
            merged[-1] = f"{merged[-1]} {line}"
    return "\n".join(merged)


def _regex_extract_srt_lines(decoded: str) -> tuple[list[str], int]:
    lines: list[str] = []
    cue_count = 0
    for raw in decoded.splitlines():
        stripped = raw.strip()
        if not stripped or _INDEX_RE.match(stripped):
            continue
        if _TIMESTAMP_RE.match(stripped):
            cue_count += 1
            continue
        lines.append(stripped)
    return lines, cue_count


def parse_subtitle_or_text(raw: bytes, extension: str) -> ParsedSubtitleResult:
    """Parse .srt (via pysrt with regex fallback) or .txt into clean joined sentences."""
    decoded, encoding = decode_text_bytes(raw)
    ext = extension.lower().strip()
    if ext == ".txt":
        lines = [line for line in decoded.splitlines() if line.strip()]
        return ParsedSubtitleResult(
            text=_merge_and_dedupe_lines(lines),
            encoding=encoding,
            cue_count=len(lines),
            used_fallback=False,
        )
    try:
        subs = pysrt.from_string(decoded, error_handling=pysrt.ERROR_RAISE)
        if len(subs) == 0:
            raise ValueError("Empty pysrt output")
        lines = [part for item in subs for part in item.text.splitlines() if part.strip()]
        return ParsedSubtitleResult(
            text=_merge_and_dedupe_lines(lines),
            encoding=encoding,
            cue_count=len(subs),
            used_fallback=False,
        )
    except (pysrt.Error, ValueError):
        lines, cue_count = _regex_extract_srt_lines(decoded)
        return ParsedSubtitleResult(
            text=_merge_and_dedupe_lines(lines),
            encoding=encoding,
            cue_count=cue_count,
            used_fallback=True,
        )
