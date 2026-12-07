# P4c implementation report

## Summary

Implemented and verified Lexidia P4c: offline General American phonetics seed datasets in `data/seeds/phonetics/` (`arpabet_ipa.json` 41 phoneme definitions, `simple_symbols.json` respellings, and `minimal_pairs.json` 44 curated contrast-grouped minimal pairs), `nlp/pronunciation.py` phoneme breakdown adapter, `services/phonetics/` (`get_phonetics_chart`, `get_pronunciation` via `cmudict`, `generate_symbol_match_drills`, and `generate_minimal_pair_drills` with optional Zipf-filtered `cmudict` 1-phoneme-diff expansion), `/api/phonetics/*` endpoints, and the `/phonetics` UI with grouped vowel/consonant charts, `localStorage`-persisted `IPA` vs `Simple symbols` toggle, browser TTS example playback, both interactive drill modes, and explicit out-of-scope notice regarding live microphone scoring.

`python scripts/check_gate.py --phase P4c` passed with 0 static violations, Ruff clean across 195 files, and **143 passed** tests. `python scripts/smoke_test.py --phase P4c` passed all live HTTP, OpenAPI, page asset, chart, lookup, not-found, and drill endpoints.

## New/changed files

- **Seeds:** `data/seeds/phonetics/{arpabet_ipa,minimal_pairs,simple_symbols}.json`.
- **NLP, schemas, services & routes:** `backend/app/nlp/pronunciation.py`, `backend/app/schemas/phonetics.py`, `backend/app/services/phonetics/{__init__,drills,seeds,service}.py`, `backend/app/api/routes/phonetics.py`, `backend/app/web/pages.py`, `backend/app/main.py`.
- **Frontend:** `frontend/templates/layouts/base.html`, `frontend/templates/pages/phonetics.html`, `frontend/static/css/pages/phonetics.css`, `frontend/static/js/pages/phonetics.js`.
- **Tests & smoke:** `tests/unit/{test_phonetics,test_frontend_sources}.py`, `tests/integration/{test_p4c_phonetics_api,test_health,test_pages,test_words_review_api}.py`, `scripts/smoke_test.py`.
- **Docs:** `docs/{API,PROGRESS}.md`, `docs/reports/P4c.md`.

## Real verification output

Command: `python scripts/check_gate.py --phase P4c`

```text
Static gate: 0 violation(s)
All checks passed!
195 files already formatted
143 passed, 1 warning in 41.57s
Gate P4c: PASS
```

Command: `python scripts/smoke_test.py --phase P4c`

```text
{"llm_provider": "mock", "spacy_model_loaded": true, "status": "ok", "version": "0.1.0"}
P4c phonetics chart, cmudict lookup, and drills verified
Smoke P4c: PASS
```

## Limitations

- Audio playback uses the client browser Web Speech API (`speechSynthesis`) rather than studio recordings, and General American `cmudict` citation pronunciations exclude regional accents or live microphone pronunciation scoring (explicitly noted in UI and API responses). Browser rendering and Web Speech UI controls will be verified in the pre-FINAL browser verification pass.

## Acceptance checklist

- [x] `data/seeds/phonetics/` includes documented `arpabet_ipa.json`, `simple_symbols.json`, and 44 curated contrast-grouped minimal pairs (`minimal_pairs.json`).
- [x] `get_pronunciation` returns `cmudict`-derived IPA, simplified respelling, and phoneme breakdown, with clean `found=false` responses for unknown words.
- [x] `symbol_match` and `minimal_pair` drills support optional Zipf-filtered 1-phoneme-diff `cmudict` expansion without blocking runtime latency.
- [x] `/phonetics` UI provides grouped chart, `localStorage` IPA/Simple notation toggle, TTS click-to-hear tiles, interactive drills with running score, and explicit TTS/out-of-scope notice.
