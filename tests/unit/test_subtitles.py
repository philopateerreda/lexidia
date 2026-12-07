"""Unit tests for SRT/TXT decoding, cleaning, sentence rejoining, and regex fallback."""

from pathlib import Path

from backend.app.core.config import PROJECT_ROOT
from backend.app.nlp.subtitles import decode_text_bytes, parse_subtitle_or_text


def test_decode_text_bytes_reports_bom_utf8_and_latin1() -> None:
    """UTF-8-SIG, UTF-8, and Latin-1 encodings decode cleanly and report their format."""
    bom_text, bom_enc = decode_text_bytes("\ufeffCafé morning".encode("utf-8"))
    assert bom_enc == "utf-8-sig" and bom_text == "Café morning"

    utf_text, utf_enc = decode_text_bytes("Simple café".encode())
    assert utf_enc == "utf-8" and utf_text == "Simple café"

    lat_text, lat_enc = decode_text_bytes("Resumé café".encode("latin-1"))
    assert lat_enc == "latin-1" and lat_text == "Resumé café"


def test_pysrt_cleaning_rejoins_sentences_and_dedupes() -> None:
    """Tags, speaker labels, cues, music notes, and consecutive repeats are stripped cleanly."""
    srt_path = Path(PROJECT_ROOT / "tests" / "fixtures" / "media" / "sample.srt")
    parsed = parse_subtitle_or_text(srt_path.read_bytes(), ".srt")
    assert parsed.used_fallback is False
    assert parsed.encoding == "utf-8"
    assert "<i>" not in parsed.text and "{\\an8}" not in parsed.text
    assert "JOHN:" not in parsed.text and "SARAH:" not in parsed.text
    assert "[sighs" not in parsed.text and "♪" not in parsed.text
    assert "We need to recalibrate the instruments before the storm arrives." in parsed.text
    assert parsed.text.count("She showed remarkable resilience") == 1


def test_malformed_srt_uses_regex_fallback_and_handles_txt() -> None:
    """Malformed SRT cues trigger the regex fallback; TXT files parse cleanly too."""
    malformed = (
        b"1\n00:00:01,000 --> INVALID\nUnexpected detour\n\n"
        b"2\n00:00:02,000 --> 00:00:04,000\nby the harbor.\n"
    )
    parsed_srt = parse_subtitle_or_text(malformed, ".srt")
    assert parsed_srt.used_fallback is True
    assert "Unexpected detour by the harbor." in parsed_srt.text

    parsed_txt = parse_subtitle_or_text(b"- NARRATOR: Quiet evening\nin the valley.\n", ".txt")
    assert parsed_txt.used_fallback is False
    assert parsed_txt.text == "Quiet evening in the valley."
