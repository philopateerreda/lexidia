# Build Progress

Authoritative specification: `docs/BUILD_SPEC.md`.

## Current state

- Completed phases: **P0, P1a, P1b, P2a, P2b, P3a, P3b, P3c, P4a, P4b, P4c, FINAL**.
- **FINAL** hardening, documentation, dependency notices, `scripts/seed_dev_data.py`, fresh-setup DB verification, live browser verification fixes, `check_gate.py --phase FINAL` (**144 passed**, 0 static violations), and `smoke_test.py --phase FINAL` are all complete and verified.
- Workspace started empty on 2026-12-06.
- Local Python: 3.11.9; `.venv` uses the same version.
- Docker CLI: 28.4.0. `docker compose config` passed in P0. `docker info` confirms the Docker Linux daemon remains unavailable on this host, so container build/runtime remain unverified.
- Legacy source `D:\progs\IDE\MainProjs\NLP\textAnalytics` remains strictly read-only.
- The local generated database contains real starter definitions plus idempotently seeded demo data and is ignored by Git.

## Phase log

### FINAL — 2026-12-07

Completed final repository hardening, fresh-setup verification, browser QA fixes, and complete handover docs:

- Added idempotent demo seeder (`scripts/seed_dev_data.py` + `tests/unit/test_seed_dev_data.py`) and fixed `starter.py` NLTK path resolution for isolated fresh-DB builds.
- Executed real Chromium verification across `1280x800` desktop and `375x700` mobile Light/Dark themes and fixed mobile `/media` table containment, `/chat` above-fold composer + persistent suggestion dismissal, missing `.visually-hidden` utility rule, modal layout/Watch/Image/Related sizing, and Dark mode tile contrast (`docs/MANUAL_QA.md`).
- Updated complete documentation (`README.md`, `THIRD_PARTY_NOTICES.md`, `docs/ARCHITECTURE.md` with Mermaid flow diagram, `docs/API.md`, `docs/DATA_MODEL.md`, `docs/DECISIONS.md` incl. `"Proposed, not built"`, `docs/MANUAL_QA.md`, and `docs/reports/FINAL.md`).
- Verified fresh temporary SQLite DB (`2000` starter definitions + demo data, `integrity_check=ok`), `node --check` on all JS modules, `python scripts/check_gate.py --phase FINAL` (**144 passed**, 0 static violations, 197 files formatted), and `python scripts/smoke_test.py --phase FINAL`.

Full evidence: `docs/reports/FINAL.md`.

### P4c — 2026-12-07

Implemented and verified the complete P4c vertical slice:

- Added `data/seeds/phonetics/{arpabet_ipa,simple_symbols,minimal_pairs}.json` (41 phoneme definitions and 44 minimal pairs grouped across 9 contrasts).
- Extended `nlp/pronunciation.py` with phoneme-step output and added `services/phonetics/` (`get_phonetics_chart`, `get_pronunciation`, `symbol_match`, and `minimal_pair` drills with Zipf-filtered `cmudict` expansion).
- Exposed `/api/phonetics/{chart,pronounce/{word},drills/symbol-match,drills/minimal-pairs}` and the `/phonetics` UI with `localStorage` IPA vs. Simple toggle, clickable TTS tiles, interactive drills, and explicit audio-scope notice.
- Verified with `python scripts/check_gate.py --phase P4c` (**143 passed**), `python scripts/smoke_test.py --phase P4c`, and `node --check`.

Full evidence: `docs/reports/P4c.md`.

### P4b — 2026-12-07

Implemented and verified the complete P4b vertical slice:

- Added `services/wordmap/` combining WordNet synonyms/antonyms/hypernyms/hyponyms, context/chat co-occurrence, and precomputed normalized `float32` `en_core_web_md` vector similarity via `matrix @ vec` cached at `data/cache/word_vectors.npz` and memory, plus an `(lemma, depth, max_nodes)` LRU cache.
- Exposed `GET /api/wordmap/{lemma}?depth=1|2&max_nodes=` capped at `60` nodes and `GET /wordmap`.
- Built `scripts/fetch_vendor_assets.py` to vendor pinned Cytoscape.js `3.30.2` into `frontend/static/vendor/cytoscape.min.js`, `components/graphView.js`, `/wordmap` UI, and Word Modal v4 `"Related"` tab (`depth=1`, `max_nodes=20`).
- Verified with `python scripts/check_gate.py --phase P4b` (**138 passed**), `python scripts/smoke_test.py --phase P4b`, `python scripts/fetch_vendor_assets.py`, and `node --check`.

Full evidence: `docs/reports/P4b.md`.

### P4a — 2026-12-07

Implemented and verified the complete P4a vertical slice:

- Added fixed 11-category `ErrorCategory` enum, `20261207_0008_fault_analytics` (`error_logs`, `error_category_stats`, `milestones`), and prompts `fault_analysis.j2`, `fault_drill_choices.j2`, and `fault_judge.j2`.
- Implemented silent background chat analysis via `FastAPI BackgroundTasks` opening dedicated sessions (`write_transaction` with `BEGIN IMMEDIATE`), multiplicative mastery penalty for `related_lemma` matches, and one-time milestone triggers at `3+` occurrences and `15+` clean turns.
- Added `/api/faults/summary`, `/api/faults/drills`, `/api/faults/drills/{id}/answer`, and the `/faults` dashboard page.
- Verified with `python scripts/check_gate.py --phase P4a` (**134 passed**), `python scripts/smoke_test.py --phase P4a`, `python scripts/migrate.py`, and `node --check`.

Full evidence: `docs/reports/P4a.md`.

### P3c — 2026-12-07

Implemented and verified the complete P3c vertical slice:

- Added `20261207_0007_word_images` (`word_images` unique on `(lemma, prompt_hash)`, `user_words.chosen_image_id` FK with `ON DELETE SET NULL`).
- Implemented `PlaceholderImageProvider` (XML-escaped SVG), `OpenAICompatImageProvider` (sync `httpx.Client` without key disclosure), UUID disk caching under `data/cache/images/`, and `/api/words/{lemma}/images` + `/api/images/{id}/file` routes.
- Upgraded Word Modal to v3 (`Definition`, `Context`, `Watch`, `Image` tabs) with `youglish.js` gated by `YOUGLISH_ENABLED`, editable illustration prompts, thumbnail selection, and placeholder mode notices.
- Verified with `python scripts/check_gate.py --phase P3c` (**127 passed**), `python scripts/smoke_test.py --phase P3c`, `python scripts/migrate.py`, and `node --check`.

Full evidence: `docs/reports/P3c.md`.

### P3b — 2026-12-07

Implemented and verified the complete P3b vertical slice:

- Added `20261207_0006_characters_media_summary` (`characters`, `media_sources.summary`, `chat_sessions.character_id`, `chat_sessions.media_source_id`), idempotent built-in seeding (`data/seeds/characters.json`), and custom character CRUD protecting built-ins.
- Added `POST /api/media/{id}/summarize` (`services/media/summary.py`, `media_summary.j2`) and extended `services/chat/prompt_builder.py` to compose base rules, character persona, user CEFR, targets, and media context.
- Added `/characters` page with `speechSynthesis.getVoices()` voice picker/preview, Import page "Summarize"/"Chat about this", and Chat character selector + character TTS voice playback.
- Verified with `python scripts/check_gate.py --phase P3b` (**119 passed**), `python scripts/smoke_test.py --phase P3b`, `python scripts/migrate.py`, and `node --check`.

Full evidence: `docs/reports/P3b.md`.

### P3a — 2026-12-07

Implemented and verified the complete P3a vertical slice:

- Added `nlp/subtitles.py` (`pysrt` + regex fallback, UTF-8 / UTF-8-SIG / Latin-1 decoding, cue/speaker/tag stripping, deduplication, sentence rejoining).
- Added `20261207_0005_create_media` (`media_sources`, `media_words`), Krashen *i+1* CEFR/Zipf scoring (`services/media/scoring.py`), UUID upload handling (`services/media/service.py`), `/api/media` endpoints, and `/media` Import UI.
- Verified with `python scripts/check_gate.py --phase P3a` (**113 passed**), `python scripts/smoke_test.py --phase P3a`, `python scripts/migrate.py`, and `node --check`.

Full evidence: `docs/reports/P3a.md`.

### P2b — 2026-12-07

Implemented and verified the complete P2b vertical slice:

- Added `suggest_words.j2`, `word_contrast.j2`, `word_scene.j2`, and deterministic offline `MockLLMProvider` handlers.
- Added `services/chat/suggestions.py` (`GET /api/chat/sessions/{id}/suggestions`) with deterministic 10-word candidate pool, fast-tier LLM selection validated against the pool, and clean `source: "fallback"` fallback.
- Added `services/vocab/insights.py` (`POST /api/words/{lemma}/contrast` using WordNet synonyms + stored collocations; `POST /api/words/{lemma}/scene` for sensory mental scenes).
- Added `core/tts.js`, Chat header auto-play/rate controls, per-reply speaker buttons, Chat suggestion card (modal open, insert, pin, dismiss, inline deck target picker), and Word Modal v2 insight panels.
- Verified with `python scripts/check_gate.py --phase P2b` (**104 passed**), `python scripts/smoke_test.py --phase P2b`, and `node --check`.

Full evidence: `docs/reports/P2b.md`.

### P2a — 2026-12-07

Implemented the complete P2a vertical slice and global UI/UX polish:

- Added `20261207_0004_user_calibration` (`users.cefr_estimate`, `users.calibrated_at`, and CEFR check constraint).
- Seeded three A2–C2 calibration passages (`data/seeds/calibration_passages.json`), optional Kaggle CEFR text CSV importer helper, `POST /api/calibration/sessions`, `POST /api/calibration/{session_id}/submit`, and `GET /api/calibration/status`, labeling all CEFR results explicitly as approximate.
- Added `PUT /api/words/{word_id}/target` (cap `TARGET_WORD_LIMIT=20`), shared spaCy `match_targets` in `nlp/analyzer.py`, `is_meta_question` guard, mastery updates (`MASTERY_GAIN=0.25`), `meta.used_targets` recording, and cooldown-gated (`IMPLICIT_REVIEW_COOLDOWN_HOURS=12`) implicit `Good` FSRS reviews via `scheduler.py`.
- Upgraded shell, typography, modal, dictionary, bounded chat workspace, review card, words table, stories layout, and built `/calibration` with clickable tokens and band breakdowns.
- Verified with `python scripts/check_gate.py --phase P2a` (**100 passed**), `python scripts/smoke_test.py --phase P2a`, `python scripts/migrate.py`, `node --check`, and real browser inspection across light/dark desktop and 375px mobile.

Full evidence: `docs/reports/P2a.md`.

### P1b — 2026-12-06

Implemented the complete P1b vertical slice while preserving P0/P1a behavior and stopping before P2a:

- Frozen synchronous provider interface, OpenAI-compatible `httpx.Client` provider, deterministic offline mock, safe error mapping, StrictUndefined prompt rendering, fast/smart tiers, bounded history, and exactly one structured-JSON repair retry.
- Typed `chat_sessions`/`chat_messages` models and exactly one new migration, `20261206_0003`, with only P1b fields, constraints, indexes, and cascades.
- Owned chat create/list/detail/message APIs, full persisted threads, capped outbound history, provider/model metadata, and atomic user/assistant writes after the provider call.
- Marked smart-tier story JSON, automatic due/low-mastery or explicit learning-word selection, real spaCy lemma/phrase validation, one correction attempt, and truthful final found/missing results.
- Complete Chat and Stories pages with safe marked rendering, session/picker management, keyboard composer, loading/empty/error/retry states, and source/context-preserving word capture.
- Extensive provider/prompt/service/selection/chat/story/frontend tests and phase-aware real-subprocess smoke coverage.

Verification results:

- `python scripts/check_gate.py --phase P1b`: PASS; 0 static violations, Ruff lint passed, 123 files formatted, **90 tests passed** with one visible upstream Starlette deprecation warning in 15.95 seconds.
- `node --check` over every core/component/page JavaScript module: PASS with no output.
- `python scripts/smoke_test.py --phase P1b`: PASS using isolated migrated/seeded data, real Uvicorn subprocess, deterministic mock provider, and real spaCy/FSRS. All five pages, assets, exact OpenAPI scope, old dictionary/deck/review flows, chat persistence, automatic/explicit stories, NLP results, and later-route 404s passed; child cleanup completed.
- `python scripts/migrate.py`: PASS on the local database. Head `20261206_0003`, 2,000 preserved definitions, empty new chat tables, and `integrity_check=ok` verified directly.

Limitations:

- No built-in browser runner was available. HTML/API/module/syntax/static interaction checks passed, but visual rendering, actual pointer/keyboard events, native dialog behavior, 360px responsiveness, reduced motion, and WCAG inspection were not exercised in a browser. The checklist is in `docs/MANUAL_QA.md`.
- No live OpenAI-compatible service or credentials were used. Request/response, tier, timeout, transport, non-200, malformed-payload, and sanitization behavior is covered by offline `httpx.MockTransport` tests; interoperability with a specific external server remains unverified.
- The upstream Starlette test-client deprecation warning remains visible and unfiltered. Docker runtime and remote CI remain unverified on this host.

Full evidence and file inventory: `docs/reports/P1b.md`.

### P1a — 2026-12-06

Implemented the complete P1a vertical slice:

- Typed dictionary/vocabulary/review models and exactly one new Alembic revision, `20261206_0002`, including external-content FTS5, insert/update/delete triggers, constraints, indexes, and cascades.
- Oxford/generic/OPTED CSV, streamed plain/gzip Kaikki JSONL, CEFR and IPA enrichment, schema detection, normalization, real Zipf values, chunked idempotent writes, and FTS synchronization.
- A real offline starter builder using WordNet glosses/examples, cmudict-derived IPA, wordfreq Zipf, and explicitly approximate CEFR bands. It imports actual supported raw files when present.
- Ranked FTS5 search, spaCy word/phrase lookup with surface fallback and deck metadata, idempotent vocabulary lifecycle operations, due queues, persistent reviews, statistics, and first-review-based UTC-day new-card limits.
- Real `fsrs` 6.3.4 serialization, scheduling, and four-way previews confined to `services/flashcards/scheduler.py`.
- The complete A9 token/component system, responsive shell, theme restoration/toggle, badges, dev-only styleguide, safe shared modal/toast/capture, and interactive Dictionary/Review/Words pages.
- Sole-fetch and escaped-HTML boundaries, recursive definition capture, Space/1–4 review controls, and loading/empty/error states.
- Page/module/API/architecture tests and phase-aware finite subprocess smoke coverage.

Verification results:

- `python scripts/build_starter_dictionary.py`: PASS; observed `raw_files=0 starter_inserted=0 total_definitions=2000` on the idempotent rebuild.
- Direct database inspection: 2,000 definitions, 2,000 distinct lemmas, 2,000 approximate-CEFR starter rows, FTS matches for `learning`, revision `20261206_0002`, integrity `ok`.
- `python scripts/check_gate.py --phase P1a`: PASS; 0 static violations, Ruff lint passed, 95 files formatted, **52 tests passed** with one visible upstream Starlette deprecation warning in 10.74 seconds.
- `node --check` over every core/component/page JavaScript module: PASS with no output.
- `python scripts/smoke_test.py --phase P1a`: PASS using isolated seeded data and a real subprocess server. Pages/assets, exact OpenAPI scope, search/lookup, full vocabulary lifecycle, real FSRS review/previews, counters/cascades, and future-route 404s passed. Child termination and cleanup completed.

Limitations:

- No built-in browser runner was available. HTML/API/module/syntax/static interaction checks passed, but visual rendering, actual pointer/keyboard events, 360px responsiveness, theme paint behavior, WCAG inspection, and native-dialog interaction were not exercised in a browser. The exact manual checklist is in `docs/MANUAL_QA.md`.
- The upstream Starlette test-client deprecation warning remains visible and unfiltered.
- Docker runtime and remote CI remain unverified on this host.
- No external raw dictionary dataset was present; all format behavior is fixture-tested, while the populated 2,000-word database uses local WordNet/cmudict/wordfreq data.

Full evidence and file inventory: `docs/reports/P1a.md`.

### P0 — 2026-12-06

Implemented and documented the P0 foundation: settings, synchronous SQLite/SQLAlchemy infrastructure, UTC handling and immediate write retries, users migration/default-user bootstrap, FastAPI factory/lifespan, health route, schemas/errors, real NLP resources and analysis, operational scripts, tests, Docker/CI/pre-commit configuration, and documentation.

Verification results:

- `python scripts/setup_nlp_data.py`: PASS, including idempotent repeat; `en_core_web_md` 3.8.0, 300-dimensional vectors, WordNet, and 126,052 cmudict entries verified.
- Migration/backup: PASS at then-head `20261206_0001`; timestamped backup integrity-checked.
- `python scripts/check_gate.py --phase P0`: PASS with 0 static violations, Ruff lint/format, and 26 tests.
- `python scripts/smoke_test.py --phase P0`: PASS with health, exact health-only OpenAPI scope, docs, and future-route 404s against a bounded subprocess server.
- All 18 direct dependency pins matched installed versions and `pip check` passed.
- `docker compose config`: PASS; daemon-backed build/runtime remained unavailable.

Legacy audit:

- `docs/LEGACY_AUDIT.md` covers 20,782 files and 691,031,976 bytes with zero inspection errors; all discovered files were hashed and type-appropriately inspected.
- No legacy source was edited. Pre-existing modified/untracked legacy entries were documented without asserting their origin.

Deviations and limitations:

- `.venv` is the documented, Git-ignored local root-layout exception.
- The structural PDF inspection limitation is recorded in the audit.
- Docker runtime and remote CI were not verified; local verification used Python 3.11.9/Windows.

Full evidence: `docs/reports/P0.md`.
