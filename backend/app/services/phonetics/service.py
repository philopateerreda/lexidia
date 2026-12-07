"""IPA chart compilation and cmudict word pronunciation lookup service."""

import re
from pathlib import Path

from backend.app.core.errors import ValidationFailed
from backend.app.nlp.pronunciation import phonemes_for_word
from backend.app.schemas.phonetics import (
    PhonemeSymbolResponse,
    PhoneticsChartResponse,
    WordPhonemeStep,
    WordPronunciationResponse,
)
from backend.app.services.phonetics.seeds import (
    load_arpabet_inventory,
    load_simple_symbols,
)

_WORD_RE = re.compile(r"^[a-z][a-z'-]{0,78}[a-z]?$")


def _build_symbol_response(
    item: dict[str, str],
    simple_map: dict[str, dict[str, str]],
) -> PhonemeSymbolResponse:
    ipa = str(item["ipa"])
    simple = simple_map.get(ipa, {}).get("respelling", ipa)
    return PhonemeSymbolResponse(
        arpabet=str(item["arpabet"]),
        ipa=ipa,
        simple=simple,
        group=item["group"],  # type: ignore[arg-type]
        example_word=str(item["example_word"]),
        cue=str(item["cue"]),
    )


def get_phonetics_chart(data_dir: Path | None = None) -> PhoneticsChartResponse:
    """Return grouped vowel/diphthong and consonant inventory with honest TTS scope notes."""
    symbols = load_arpabet_inventory(data_dir)
    simple_map = load_simple_symbols(data_dir)
    vowels: list[PhonemeSymbolResponse] = []
    consonants: list[PhonemeSymbolResponse] = []
    for item in symbols:
        entry = _build_symbol_response(item, simple_map)
        if entry.group in {"vowel", "diphthong"}:
            vowels.append(entry)
        else:
            consonants.append(entry)
    return PhoneticsChartResponse(
        vowels=vowels,
        consonants=consonants,
        audio_note=(
            "Audio examples use your browser's local Web Speech TTS voice "
            "(General American citation forms)."
        ),
        scope_note="Microphone pronunciation scoring is out of scope.",
    )


def get_pronunciation(
    word: str,
    data_dir: Path | None = None,
) -> WordPronunciationResponse:
    """Look up cmudict ARPABET phonemes, IPA, and simple respelling for a word."""
    cleaned = " ".join(word.strip().lower().split())
    if not cleaned or not _WORD_RE.match(cleaned):
        raise ValidationFailed("Enter one alphabetical English word to look up pronunciation.")
    pairs = phonemes_for_word(cleaned)
    if not pairs:
        return WordPronunciationResponse(
            word=cleaned,
            found=False,
            message=f"'{cleaned}' was not found in the offline CMU pronunciation dictionary.",
        )
    simple_map = load_simple_symbols(data_dir)
    inventory = {str(item["arpabet"]): item for item in load_arpabet_inventory(data_dir)}
    steps: list[WordPhonemeStep] = []
    for arpabet, ipa in pairs:
        simple = simple_map.get(ipa, {}).get("respelling", ipa)
        example = (
            inventory.get(arpabet, {}).get("example_word")
            or simple_map.get(ipa, {}).get("example_word")
            or cleaned
        )
        steps.append(
            WordPhonemeStep(
                arpabet=arpabet,
                ipa=ipa,
                simple=simple,
                example_word=example,
            )
        )
    return WordPronunciationResponse(
        word=cleaned,
        found=True,
        ipa=f"/{''.join(step.ipa for step in steps)}/",
        simplified="·".join(step.simple for step in steps),
        phonemes=steps,
    )
