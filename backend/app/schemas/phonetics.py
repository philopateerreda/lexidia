"""Typed schemas for IPA chart, word pronunciation lookup, and phonetics drills."""

from typing import Literal

from pydantic import BaseModel, Field


class PhonemeSymbolResponse(BaseModel):
    """Describe one phoneme symbol in IPA and learner-friendly simplified notation."""

    arpabet: str
    ipa: str
    simple: str
    group: Literal["vowel", "diphthong", "consonant"]
    example_word: str
    cue: str


class PhoneticsChartResponse(BaseModel):
    """Return grouped vowels and consonants plus honest TTS scope notes."""

    vowels: list[PhonemeSymbolResponse]
    consonants: list[PhonemeSymbolResponse]
    audio_note: str
    scope_note: str


class WordPhonemeStep(BaseModel):
    """Represent one phoneme inside an analyzed word pronunciation."""

    arpabet: str
    ipa: str
    simple: str
    example_word: str


class WordPronunciationResponse(BaseModel):
    """Return cmudict IPA, simplified respelling, and clean not-found handling."""

    word: str
    found: bool
    ipa: str | None = None
    simplified: str | None = None
    phonemes: list[WordPhonemeStep] = Field(default_factory=list)
    message: str | None = None


class SymbolMatchChoice(BaseModel):
    """Serialize one candidate symbol option supporting IPA or simple display."""

    ipa: str
    simple: str
    arpabet: str


class SymbolMatchDrillItem(BaseModel):
    """Serialize one symbol-matching drill item anchored by a real example word."""

    id: str
    group: str
    example_word: str
    cue: str
    correct_ipa: str
    correct_simple: str
    choices: list[SymbolMatchChoice]


class SymbolMatchDrillsResponse(BaseModel):
    """Return symbol-match pronunciation drills."""

    items: list[SymbolMatchDrillItem]


class MinimalPairItem(BaseModel):
    """Serialize one minimal-pair discrimination drill item."""

    id: str
    contrast_group: str
    word_a: str
    ipa_a: str
    word_b: str
    ipa_b: str
    target_word: str
    source: Literal["curated", "cmudict_expanded"]


class MinimalPairDrillsResponse(BaseModel):
    """Return available contrast groups and minimal-pair drill items."""

    contrast_groups: list[str]
    items: list[MinimalPairItem]
