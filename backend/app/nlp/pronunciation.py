"""cmudict ARPABET-to-IPA adapter with no database dependency."""

from functools import lru_cache

import cmudict

_ARPABET_IPA = {
    "AA": "ɑ",
    "AE": "æ",
    "AH": "ʌ",
    "AO": "ɔ",
    "AW": "aʊ",
    "AY": "aɪ",
    "EH": "ɛ",
    "ER": "ɝ",
    "EY": "eɪ",
    "IH": "ɪ",
    "IY": "i",
    "OW": "oʊ",
    "OY": "ɔɪ",
    "UH": "ʊ",
    "UW": "u",
    "B": "b",
    "CH": "tʃ",
    "D": "d",
    "DH": "ð",
    "F": "f",
    "G": "ɡ",
    "HH": "h",
    "JH": "dʒ",
    "K": "k",
    "L": "l",
    "M": "m",
    "N": "n",
    "NG": "ŋ",
    "P": "p",
    "R": "r",
    "S": "s",
    "SH": "ʃ",
    "T": "t",
    "TH": "θ",
    "V": "v",
    "W": "w",
    "Y": "j",
    "Z": "z",
    "ZH": "ʒ",
}


@lru_cache(maxsize=1)
def cmudict_entries() -> dict[str, list[list[str]]]:
    """Return cached raw cmudict ARPABET entries with no DB coupling."""
    return cmudict.dict()


def phonemes_for_word(word: str) -> list[tuple[str, str]] | None:
    """Return `(arpabet_token, ipa_symbol)` pairs for cmudict's first pronunciation."""
    pronunciations = cmudict_entries().get(word.strip().lower())
    if not pronunciations:
        return None
    pairs: list[tuple[str, str]] = []
    for phoneme in pronunciations[0]:
        bare = phoneme.rstrip("012")
        symbol = _ARPABET_IPA.get(bare)
        if symbol is None:
            return None
        token = phoneme if (bare in {"AH", "ER"} and phoneme.endswith("0")) else bare
        if bare == "AH" and phoneme.endswith("0"):
            symbol = "ə"
        if bare == "ER" and phoneme.endswith("0"):
            symbol = "ɚ"
        pairs.append((token, symbol))
    return pairs or None


def ipa_for_word(word: str) -> str | None:
    """Return a slash-delimited IPA transliteration of cmudict's first pronunciation."""
    pairs = phonemes_for_word(word)
    if not pairs:
        return None
    return f"/{''.join(symbol for _token, symbol in pairs)}/"
