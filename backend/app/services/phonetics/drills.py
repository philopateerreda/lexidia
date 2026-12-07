"""Symbol-match and minimal-pair phonetics drills with optional Zipf-filtered expansion."""

import random
from functools import lru_cache
from pathlib import Path

from wordfreq import top_n_list

from backend.app.core.constants import FREQUENCY_LANGUAGE
from backend.app.nlp.frequency import zipf_frequency
from backend.app.nlp.pronunciation import cmudict_entries, ipa_for_word
from backend.app.schemas.phonetics import (
    MinimalPairDrillsResponse,
    MinimalPairItem,
    SymbolMatchChoice,
    SymbolMatchDrillItem,
    SymbolMatchDrillsResponse,
)
from backend.app.services.phonetics.seeds import (
    load_arpabet_inventory,
    load_minimal_pairs,
    load_simple_symbols,
)

_EXPANDED_MIN_ZIPF = 3.5


def generate_symbol_match_drills(
    data_dir: Path | None = None,
    limit: int = 8,
) -> SymbolMatchDrillsResponse:
    """Build multiple-choice symbol identification drills from the phoneme inventory."""
    inventory = load_arpabet_inventory(data_dir)
    simple_map = load_simple_symbols(data_dir)
    vowels = [item for item in inventory if item["group"] in {"vowel", "diphthong"}]
    consonants = [item for item in inventory if item["group"] == "consonant"]
    rng = random.Random(42)
    pool = [*vowels, *consonants]
    rng.shuffle(pool)
    selected = pool[:limit]
    items: list[SymbolMatchDrillItem] = []
    for idx, item in enumerate(selected):
        peer_pool = vowels if item["group"] in {"vowel", "diphthong"} else consonants
        distractors = [peer for peer in peer_pool if peer["ipa"] != item["ipa"]]
        picks = [item, *rng.sample(distractors, k=min(3, len(distractors)))]
        rng.shuffle(picks)
        correct_ipa = str(item["ipa"])
        items.append(
            SymbolMatchDrillItem(
                id=f"sym-{idx + 1}",
                group=str(item["group"]),
                example_word=str(item["example_word"]),
                cue=str(item["cue"]),
                correct_ipa=correct_ipa,
                correct_simple=simple_map.get(correct_ipa, {}).get("respelling", correct_ipa),
                choices=[
                    SymbolMatchChoice(
                        ipa=str(choice["ipa"]),
                        simple=simple_map.get(str(choice["ipa"]), {}).get(
                            "respelling", str(choice["ipa"])
                        ),
                        arpabet=str(choice["arpabet"]),
                    )
                    for choice in picks
                ],
            )
        )
    return SymbolMatchDrillsResponse(items=items)


def _phoneme_buckets(
    common_words: list[str],
    entries: dict[str, list[list[str]]],
) -> dict[tuple[int, str, str], list[tuple[str, tuple[str, ...]]]]:
    buckets: dict[tuple[int, str, str], list[tuple[str, tuple[str, ...]]]] = {}
    for word in common_words:
        prons = entries.get(word)
        if not prons:
            continue
        phonemes = tuple(ph.rstrip("012") for ph in prons[0])
        if not 2 <= len(phonemes) <= 5:
            continue
        for pos in range(len(phonemes)):
            pattern_key = (
                len(phonemes),
                str(pos),
                ".".join([*phonemes[:pos], "*", *phonemes[pos + 1 :]]),
            )
            buckets.setdefault(pattern_key, []).append((word, phonemes))
    return buckets


@lru_cache(maxsize=1)
def _discover_cmudict_pairs() -> tuple[MinimalPairItem, ...]:
    """Find common 1-phoneme-difference English minimal pairs filtered by Zipf score."""
    common_words = [
        word
        for word in top_n_list(FREQUENCY_LANGUAGE, 1800)
        if word.isalpha() and 3 <= len(word) <= 7 and zipf_frequency(word) >= _EXPANDED_MIN_ZIPF
    ]
    buckets = _phoneme_buckets(common_words, cmudict_entries())
    discovered: list[MinimalPairItem] = []
    seen_pairs: set[tuple[str, str]] = set()
    for candidates in buckets.values():
        if len(candidates) < 2:
            continue
        w1, p1 = candidates[0]
        for w2, p2 in candidates[1:]:
            pair_key = (min(w1, w2), max(w1, w2))
            if w1 == w2 or p1 == p2 or pair_key in seen_pairs:
                continue
            ipa1, ipa2 = ipa_for_word(w1), ipa_for_word(w2)
            if not ipa1 or not ipa2 or ipa1 == ipa2:
                continue
            seen_pairs.add(pair_key)
            discovered.append(
                MinimalPairItem(
                    id=f"cmu-{len(discovered) + 1}",
                    contrast_group="cmudict 1-phoneme neighbors",
                    word_a=w1,
                    ipa_a=ipa1,
                    word_b=w2,
                    ipa_b=ipa2,
                    target_word=w1,
                    source="cmudict_expanded",
                )
            )
            break
        if len(discovered) >= 16:
            break
    return tuple(discovered)


def generate_minimal_pair_drills(
    data_dir: Path | None = None,
    contrast_group: str | None = None,
    expand: bool = False,
    limit: int = 8,
) -> MinimalPairDrillsResponse:
    """Return contrast-filtered minimal-pair listening drills."""
    curated_raw = load_minimal_pairs(data_dir)
    all_groups = list(dict.fromkeys(str(item["contrast_group"]) for item in curated_raw))
    rng = random.Random(len(curated_raw))
    items: list[MinimalPairItem] = [
        MinimalPairItem(
            id=str(raw["id"]),
            contrast_group=str(raw["contrast_group"]),
            word_a=str(raw["word_a"]),
            ipa_a=str(raw["ipa_a"]),
            word_b=str(raw["word_b"]),
            ipa_b=str(raw["ipa_b"]),
            target_word=str(raw["word_a"] if idx % 2 == 0 else raw["word_b"]),
            source="curated",
        )
        for idx, raw in enumerate(curated_raw)
    ]
    if expand:
        extra = _discover_cmudict_pairs()
        if extra:
            all_groups.append("cmudict 1-phoneme neighbors")
            items.extend(extra)
    if contrast_group:
        items = [item for item in items if item.contrast_group == contrast_group]
    rng.shuffle(items)
    return MinimalPairDrillsResponse(contrast_groups=all_groups, items=items[:limit])
