# P1a implementation report

## Summary

Implemented and verified Lexidia P1a completely, preserving the P0 foundation and stopping before P1b. The application now has a real 2,000-word offline starter dictionary, pluggable idempotent imports, FTS5 search and spaCy lookup, a persistent vocabulary spine, real FSRS 6.3.4 scheduling/review history, and the complete A9 design system with interactive Dictionary, Review, and Words pages.

The final quality gate passed with zero static violations and 52 tests. The final finite subprocess smoke test passed every P1a page/API workflow with isolated seeded data and real spaCy/FSRS. Generated databases and caches remain ignored. Legacy source remains read-only. No chat, story, calibration, media, or other later-phase route/table was added.

## New/changed files

- **Models and migration:** `backend/app/models/dictionary.py`, `backend/app/models/word.py`, `backend/migrations/versions/20261206_0002_dictionary_deck.py`, and model registration in `backend/migrations/env.py`.
- **Dictionary services:** `backend/app/services/dictionary/{records,sources,storage,enrichment,importer,starter,search}.py` and package initializer.
- **Deck and vocabulary services:** `backend/app/services/flashcards/{scheduler,deck}.py`, `backend/app/services/words/{service,serializers}.py`, and package initializers.
- **NLP:** `backend/app/nlp/pronunciation.py`, including cached cmudict loading and ARPABET-to-IPA conversion.
- **Schemas and routes:** `backend/app/schemas/dictionary.py`, `backend/app/api/routes/{dictionary,words,review}.py`, and `backend/app/web/pages.py`.
- **Core/app wiring:** `backend/app/core/{config,constants,deps}.py`, `backend/app/main.py`, and `.env.example` for P1a settings, versioned templates/static files, routers, and dev-only styleguide registration.
- **Import/build tools:** `scripts/{import_dictionary,enrich_cefr,enrich_ipa,build_starter_dictionary}.py`; `scripts/smoke_test.py` now supports bounded P0/P1a phase verification.
- **Frontend base/components:** all files under `frontend/static/css/base/`, all A9 component CSS under `frontend/static/css/components/`, and page CSS under `frontend/static/css/pages/`.
- **Templates:** `frontend/templates/layouts/base.html`, `frontend/templates/partials/word_modal.html`, and Dictionary/Review/Words/styleguide templates.
- **JavaScript:** `frontend/static/js/core/{api,dom,shell}.js`, `components/{toast,wordCapture,wordModal}.js`, and all four page modules. `api.js` is the sole fetch caller; escaped `renderMarked()` is the sole HTML renderer.
- **Fixtures/tests:** Oxford/generic/OPTED/CEFR/IPA/Kaikki fixtures; importer/search/scheduler/deck/frontend unit tests; words-review/page integration tests; expanded migration, health, and shared isolated-database fixtures.
- **Documentation:** `README.md`, `THIRD_PARTY_NOTICES.md`, `docs/{API,ARCHITECTURE,DATA_MODEL,MANUAL_QA,DECISIONS,PROGRESS}.md`, and this report.

All source files remain within the frozen root layout. No runtime database, external raw dataset, `.env`, credential, or cache is intended for commit.

## PowerShell run commands

```powershell
python scripts/migrate.py
python scripts/build_starter_dictionary.py
python scripts/check_gate.py --phase P1a
python scripts/smoke_test.py --phase P1a
.\.venv\Scripts\python.exe -m pytest -q
```

Optional dataset commands:

```powershell
python scripts/import_dictionary.py D:\path\oxford.csv --format auto
python scripts/import_dictionary.py D:\path\kaikki.jsonl.gz --format kaikki --minimum-zipf 2.0
python scripts/import_dictionary.py D:\path\dictionary.csv --format generic
python scripts/enrich_cefr.py D:\path\cefr.csv
python scripts/enrich_ipa.py D:\path\ipa.csv
```

JavaScript syntax was checked over every core/component/page module with `node --check` (executed through the available Git Bash loop). It produced no errors or output.

## Real verification output

### Final complete gate

Command: `python scripts/check_gate.py --phase P1a`

```text
Static gate: 0 violation(s)

$ D:\progs\IDE\MainProjs\NLP\lexidia\.venv\Scripts\python.exe -m ruff check .
All checks passed!

$ D:\progs\IDE\MainProjs\NLP\lexidia\.venv\Scripts\python.exe -m ruff format --check .
95 files already formatted

$ D:\progs\IDE\MainProjs\NLP\lexidia\.venv\Scripts\python.exe -m pytest -q
....................................................                     [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  D:\progs\IDE\MainProjs\NLP\lexidia\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
52 passed, 1 warning in 10.74s

Gate P1a: PASS
Verified layout, AST, layering, FSRS, frontend, ruff, format, and pytest.
```

Earlier development runs exposed and corrected a missing nested-function docstring, two stale test expectations, importer formatting, and a backdated-card daily-limit edge case. No test was weakened or skipped. The backdated regression initially needed its fixture transaction closed before the next immediate write; the fixture was corrected and the behavior passes.

### Final phase-aware HTTP smoke

Command: `python scripts/smoke_test.py --phase P1a`

```text
{"llm_provider": "mock", "spacy_model_loaded": true, "status": "ok", "version": "0.1.0"}
P1a pages, static assets, FTS lookup, vocabulary lifecycle, and FSRS review verified
...
Smoke P1a: PASS
```

The unabridged run logged successful requests for health/OpenAPI, root redirect, all three pages, static tokens/page JavaScript, FTS search, `apples` lemma lookup, `take off` phrase lookup, two idempotent word creates, filtered words, due queue, Good review, three status transitions, ignore, delete, and stats. `/dev/styleguide`, `/api/chat/sessions`, `/api/stories`, and `/chat` returned 404 in `ENV=test`. Uvicorn was terminated in `finally` and the isolated directory removed.

### Starter data, migration, and integrity

Command: `python scripts/build_starter_dictionary.py` against the already populated local DB:

```text
Dictionary ready: raw_files=0 starter_inserted=0 total_definitions=2000
```

Direct SQLite inspection then returned:

```text
definitions: 2000
distinct_lemmas: 2000
sources: [('wordnet-starter-cefr-approximate', 2000)]
approximate_cefr: 2000
fts_learning_matches: 3
revision: 20261206_0002
integrity: ok
```

Thus the final build was a verified idempotent repeat, not a claim that zero rows were created initially. The existing 2,000 rows were generated earlier from real NLTK WordNet glosses with cmudict IPA and wordfreq values; no external raw file or fabricated definition was used.

## Acceptance checklist

- [x] P0 behavior preserved; current Alembic head is exactly one new P1a revision.
- [x] Frozen dictionary/user-word/review-log schema, constraints, cascades, FTS5 external content, and all three triggers.
- [x] Oxford CSV, generic/OPTED CSV, streamed JSONL/JSONL.GZ Kaikki, CEFR and IPA enrichment with fixtures.
- [x] Schema detection, trimming, malformed filtering, Zipf computation, 500-row chunks, deduplication, FTS synchronization/rebuild, and idempotence.
- [x] Real approximately-2,000-word offline starter built and rerun; approximate CEFR is explicit in API and UI.
- [x] FTS5 prefix/ranked search, spaCy single-word lemmatization, 2–3-word phrase normalization/fallback, and deck metadata.
- [x] Add/list/filter/paginate/status/ignore/remove, due queue, stats, review logs, and UTC-day new-card limits.
- [x] Installed `fsrs` 6.3.4 API used for cards, JSON serialization, reviews, and four interval previews; only `scheduler.py` imports it.
- [x] Full frozen A9 tokens/components, responsive shell CSS, theme restoration/toggle, mock/due badges, and dev-only styleguide.
- [x] Dictionary live search/modal, Review cloze/Space/1–4/interval/progress states, and Words lifecycle UI.
- [x] Shared double-click and 1–3-word capture, including inside definitions; native dialog and safe toast states.
- [x] `api.js` sole fetch caller and `dom.js` sole escaped `innerHTML`; no `onclick`, `console.log`, or raw HTML insertion elsewhere.
- [x] Phase-aware isolated subprocess smoke with bounded health polling and guaranteed child cleanup.
- [x] Required docs updated with actual output and limitations; P1b not started.

## Decisions/deviations

- One row per definition is deduplicated by `(headword_lower, definition)` so genuine senses coexist and imports remain idempotent.
- Starter CEFR uses documented Zipf bands and provenance `wordnet-starter-cefr-approximate`; this is not presented as an official level.
- FSRS fuzzing is disabled for deterministic tests/previews. Due/state/last-review are denormalized library results, not handwritten scheduling.
- New-card usage is based on each word's first review in the UTC day, including cards created earlier. Previously reviewed due cards are not blocked by the new-card limit.
- Only theme restoration is inline JavaScript. Additional design tokens are additive; frozen token values are unchanged. CSS media-query breakpoints remain literal because CSS variables cannot be used in media-query conditions.
- `.venv` remains the documented P0 root-layout exception. Runtime DB/raw data/cache files remain ignored.
- No external raw dictionary was present, so large real-world Oxford/Kaikki datasets were not downloaded or imported. Format behavior is covered by representative fixtures; the populated database uses the offline starter.

## Unverified/limitations

- No built-in browser runner was available. Actual visual rendering, pointer/keyboard event execution, 360px layout, focus order, reduced-motion behavior, native-dialog interactions, and WCAG contrast inspection were **not exercised in a browser**. HTML rendering, static asset delivery, ES-module resolution, JavaScript syntax, API workflows, and source interaction contracts were verified. `docs/MANUAL_QA.md` contains the exact remaining browser checklist.
- One upstream Starlette test-client deprecation warning remains visible; no warning was filtered.
- Docker image build/runtime and remote CI remain unverified because the current Docker Linux daemon is unavailable and no remote run was performed.
- Starter CEFR is intentionally approximate; IPA is a deterministic cmudict ARPABET-to-IPA transliteration rather than audio or human phonetic review.
- No credentials or external LLM calls were used.

## Commit list

1. `2c39cb292347d1c503491f614df9feeb562174e3` — `feat: implement verified P0 foundation` (pre-existing).
2. `3064794` — `docs: add P0 verification report` (pre-existing).
3. `feat: implement verified P1a dictionary and review` — this phase implementation, tests, frontend, documentation, and this report. A commit cannot contain its own hash; the exact hash is supplied in the final handoff and available through `git log -1`.
