# Decisions

## D001: Implement only the P0 vertical foundation

P0 delivers health, core configuration/persistence/logging/errors, the users migration, NLP primitives, operational scripts, tests, and documentation. Future tables and endpoints are not placeholders and are not exposed. `/` and dictionary search are explicitly verified absent. FSRS 6.3.4 is installed and inspected for version/API awareness but is not imported or used.

## D002: Use synchronous SQLAlchemy and route handlers

FastAPI endpoints use synchronous `def` handlers, matching the synchronous SQLAlchemy session and local SQLite architecture. Only framework-mandated lifespan/exception callbacks are asynchronous. This avoids an unnecessary async database stack in P0.

## D003: Normalize UTC at the database type boundary

SQLite stores naive UTC. `UTCDateTime` converts aware input to naive UTC and attaches UTC when reading. Naive input is treated as already-UTC. This convention is documented and unit-tested rather than relying on driver-specific timezone behavior.

## D004: Protect local SQLite writes

Each connection enables WAL, foreign keys, NORMAL synchronization, and a 30-second busy timeout. Writes use `BEGIN IMMEDIATE`; lock acquisition retries three times after the initial attempt, with exponential backoff and jitter. Commit/rollback is centralized in a context manager.

## D005: Install real NLP resources and keep tests offline

The application uses real `en_core_web_md` 3.8.0, `wordfreq`, NLTK WordNet, and packaged cmudict data. Tests use temporary local SQLite databases and the mock LLM provider. No external LLM calls are made. WordNet lives below `data/cache/nltk_data`; spaCy and cmudict live in their installed packages.

The spaCy medium model supplies 300-dimensional vectors, but P0 does not implement similarity ranking or any future feature that would consume those vectors.

## D006: Use one guarded spaCy singleton

A process-wide lock-protected loader avoids repeatedly loading the medium model. Application lifespan can preload it or defer loading when configured. NLP analysis accepts an injected pipeline for focused tests while using the singleton by default.

## D007: Treat `.venv` as the sole local root-layout exception

The build specification freezes the repository root, but the requested local toolchain requires `.venv`. The gate explicitly permits only this additional hidden directory; it does not weaken any other root check. `.venv` is ignored by Git and Docker context, and the exception is recorded here and in the P0 report. A real `.env` remains disallowed as a committed/root-gate artifact, while `.env.example` is allowed.

On Windows, `python scripts/...` re-executes once through `.venv\Scripts\python.exe`, guarded by `LEXIDIA_VENV_BOOTSTRAPPED`. On Linux/macOS and inside Docker, scripts use the active interpreter. This meets the Windows requirement without making CI or the non-Windows container depend on a Windows virtual-environment path.

## D008: Make verification executable and bounded

The P0 gate performs actual AST/static checks and runs Ruff lint, Ruff format, and pytest; it is not a marker or placeholder. The smoke test alone owns its Uvicorn subprocess, chooses a free port, polls for no more than 60 seconds, and terminates/kills the child in `finally` blocks. Test, smoke, and Ruff caches stay under `data/cache`.

## D009: Audit legacy exhaustively without adopting its architecture

Every discovered file under `D:\progs\IDE\MainProjs\NLP\textAnalytics` is listed with size, SHA-256, type, and type-appropriate inspection. First-party Python is read semantically; JSON/text/SRT, SQLite, ZIP, PDF, PYC, PE/ELF, PNG, and Git loose objects receive structural inspection. See `docs/LEGACY_AUDIT.md`.

Useful concepts carried forward are lemma/POS aggregation, sentence context, filtering, local lexical resources, and SQLite operational lessons. Legacy globals, broad scripts, direct route/database coupling, generated environments, backups, caches, and old data are not copied into application code. Legacy source access is read-only. Its Git status showed existing modified/untracked entries when inspected after the audit; no initial status baseline was captured, so the audit does not claim to establish when those entries appeared. No legacy source edits or cleanup were performed by this implementation.

The PDF inspector reports structural metadata rather than full text extraction. One digital-wordlist PDF has no directly detectable page objects with this parser; that limitation is stated in the audit instead of being misreported as a readable page count.

## D010: Keep the legacy vocabulary importer optional and schema-safe

`scripts/import_legacy_vocab.py` reads legacy `words.lemma` or `words.word`, optionally POS, in read-only mode and deduplicates case-normalized values. It inserts `learning`/`manual` rows idempotently only into an existing target matching the frozen `user_words` columns. P0 migrations deliberately do not create that table. The return/printed count is unique source rows attempted, not newly inserted rows. Fixture tests exercise fresh and repeated imports without touching the live legacy database.

## D011: Container defaults favor local safety

The image is based on Python 3.12-slim and runs as non-root. Compose binds only `127.0.0.1:8000`, uses the mock provider, disables lazy NLP loading, and stores mutable state in a named volume. Docker CLI 28.4.0 was available, but the Linux daemon named pipe was unavailable; Compose syntax can be validated locally, while image build/runtime health remains explicitly unverified until a daemon is available.

## D012: Keep dependency evidence and notices with the source

Runtime and development requirements are pinned to the actual installed versions. `THIRD_PARTY_NOTICES.md` records license metadata and upstream links for direct dependencies, the spaCy model, WordNet, and cmudict. Ruff and pytest cache paths are repository-local. The pre-commit hook uses the same Ruff version as development requirements.

## D013: Store definitions as idempotent provenance-bearing rows

P1a deduplicates on lowercase headword plus definition rather than headword alone, preserving distinct genuine senses while allowing every import to be repeated safely. Inputs are normalized into source-neutral records before 500-row SQLite batches. FTS5 uses dictionary rows as external content and is trigger-synchronized/rebuilt rather than maintained as a second hand-edited source of truth.

## D014: Make the offline starter real, deterministic, and honestly labeled

When `data/raw/` is empty, the starter builder selects common alphabetic WordNet lemmas from `wordfreq`, uses the first available WordNet synset gloss/example, derives IPA from packaged cmudict ARPABET, and computes Zipf values locally. Its frequency-band CEFR is an approximation, encoded by `wordnet-starter-cefr-approximate` and exposed as `cefr_is_approximate=true` plus `Approx.` in the UI. No definitions are generated or fabricated. Actual supported raw files are imported when present.

## D015: Delegate all scheduling to the pinned FSRS library

Only `services/flashcards/scheduler.py` imports `fsrs` 6.3.4. Cards use the library's JSON serialization and `Scheduler.review_card`; previews call the same scheduler on isolated copies. Fuzzing is disabled for deterministic behavior. The database denormalizes returned due/state/last-review values for querying, but Lexidia implements no replacement SRS mathematics.

## D016: Count new cards by first review day, not creation day

The UTC-day new-card allowance groups review logs by learner word and finds each word's first review. This correctly counts a previously added card when it is first studied today and does not count later reviews as new. Due previously studied cards bypass only the new-card throttle; known, ignored, and future cards remain excluded. A regression test backdates a card's creation to protect this behavior.

## D017: Keep browser trust boundaries narrow

`core/api.js` is the sole fetch caller. Dictionary/user content is inserted with `textContent` or text nodes. The only `innerHTML` is inside `renderMarked()` after escaping, and it permits only `**text**` conversion. Native `<dialog>`, text-node toast/chip construction, and ES modules avoid a frontend framework or bundler. Theme restoration is the sole inline script, and every static asset URL is versioned.

## D018: Make phase smoke coverage exercise a real isolated vertical flow

The P1a smoke test seeds a temporary migrated dictionary, starts and always terminates its own Uvicorn subprocess, and checks real HTTP pages/assets plus the complete dictionary-to-deck-to-review-to-delete flow. It verifies exact OpenAPI scope and future-route absence rather than treating import-time or template-only checks as sufficient. Interactive visual/browser checks remain separately documented when no browser runner is available.

## D019: Keep LLM access synchronous, tiered, and sanitized

P1b uses the frozen synchronous `LLMProvider.chat(...)` interface. The OpenAI-compatible implementation uses `httpx.Client`; no provider is implicitly substituted after failure. Fast/smart model names default independently to `LLM_MODEL`, while URL, key, timeout, and maximum tokens remain Settings. Timeout, transport, HTTP-status, and malformed-response failures become stable `ExternalServiceError` messages without response bodies or credentials. Tests inject `httpx.MockTransport`, and normal development remains deterministic with the offline mock.

## D020: Separate JSON repair from story correction

Structured completion receives exactly one repair request after either malformed JSON or Pydantic schema failure. Provider/transport failures are not repairable parse errors. Story generation adds a separate, single correction request only when real NLP validation finds missing targets; therefore one story can require at most the initial JSON repair plus one correction, never an unbounded per-word loop. Final `found`/`missing` are recomputed from the prose actually returned.

## D021: Do not hold SQLite write locks during provider calls

Chat loads its owned session/history and completes the provider request before beginning the atomic user/assistant write. The request-scoped read transaction is closed before `BEGIN IMMEDIATE`, then ownership is checked again inside the write transaction. Provider failure leaves no orphan learner message. Full history stays in SQLite, but outbound messages retain the system instruction and newest `CHAT_HISTORY_MESSAGES` entries only.

## D022: Preserve capture provenance without expanding HTML trust

Chat and story output continues through escaped `renderMarked()`; all other dynamic content uses text nodes. Word capture supplies the containing message/story sentence, `chat` or `story` source, and optional source reference ID to the shared modal and Add request. Chat capture context is attached to the message body rather than its role label. Story responses are intentionally not persisted in P1b, and no later-phase table/column is introduced for provenance.

## D023: Share spaCy lemma/n-gram target matching across stories and chat tracking

`backend/app/nlp/analyzer.py` hosts `match_targets()`, allowing both `services/story/validation.py` and `services/vocab/tracking.py` to match single words and 2–3 word phrases cleanly without duplicating tokenization logic or allowing substring false positives.

## D024: Keep calibration sessions out of free-chat history and preserve existing FSRS cards

Calibration sessions use `chat_sessions(mode='calibration')` for session ID continuity and audit logs while `GET /api/chat/sessions` excludes calibration mode so the Chat sidebar stays uncluttered. Submitting calibration leaves existing `learning` FSRS schedules untouched and updates `users.cefr_estimate` only as an explicitly approximate estimate.

## D025: Keep mastery bars and chat layout within zero-inline-style vanilla constraints

Mastery progress bars in Words and Word Modal use native semantic `<progress>` elements styled via `progress-bar.css`, while the Chat workspace uses a viewport-aware CSS height token (`--chat-workspace-h`) in `tokens.css` rather than inline styles or JavaScript layout mutation.

## D026: Resolve WordNet corpora safely across test and production data directories

`services/vocab/insights.py` adds both `DATA_DIR/cache/nltk_data` and `PROJECT_ROOT/data/cache/nltk_data` to `nltk.data.path` and catches `LookupError` gracefully so WordNet synonym lookup works identically when `DATA_DIR` is pointed to an isolated temporary folder during tests or smoke runs.

## D027: Defer media summary column to P3b and enforce streaming upload bounds in routes

`media_sources.summary` is deferred to P3b's migration (`0006`) so P3a contains only P3a columns. `POST /api/media` reads at most `MAX_UPLOAD_MB * 1024 * 1024 + 1` bytes synchronously before validating in `services/media/service.py`, avoiding unbounded memory consumption on oversized uploads.

## D028: Scope static frontend scanning away from vendored third-party UMD bundles

`scripts/fetch_vendor_assets.py` vendors pinned Cytoscape.js UMD into `frontend/static/vendor/cytoscape.min.js` for offline Word Map rendering. `scripts/gate_checks.py` excludes only `frontend/static/vendor/` from first-party string pattern scans while continuing to enforce strict `innerHTML`, `console.log`, and `onclick` boundaries on all first-party HTML, CSS, and JS modules.

## D029: Overlay live deck mastery atop LRU-cached Word Map graph topologies

`services/wordmap/service.py` caches static `(data_dir, user_id, lemma, depth, max_nodes)` graph topology in a bounded `OrderedDict` LRU while hydrating `in_deck`, `status`, and `mastery` from SQLite per request so saved cards or ratings appear immediately without recomputing `word_vectors.npz` dot products.

## D030: Reuse CMUdict General American inventory with explicit browser-TTS scope boundaries

Phonetics lookup and drills derive ARPABET and IPA directly from packaged `cmudict` plus curated `data/seeds/phonetics/` mappings, while minimal-pair expansion scans a bounded Zipf-filtered common-word index once per process (`_discover_cmudict_pairs`). Audio output uses Web Speech TTS and explicitly omits client-side acoustic scoring.

## Proposed, not built

The following capabilities were intentionally excluded to keep Lexidia single-user, offline-capable, maintainable, and fast on local workstations:

1. **Multi-user authentication & cloud sync:** Local user ID `1` only; exposing over untrusted networks requires adding external reverse-proxy auth or multi-tenant sessions later.
2. **Acoustic microphone pronunciation scoring:** Phonetics pairs browser TTS listening with CMUdict phonemic breakdowns; real forced-alignment phoneme scoring requires an external speech/ASR model and WebRTC audio capture.
3. **Distributed job queues (Celery / Redis / RQ):** Silent fault analysis runs cleanly inside FastAPI `BackgroundTasks` with SQLite `BEGIN IMMEDIATE` retries without extra daemon dependencies.
4. **Frontend JS bundler / SPA framework (React / Vite / Tailwind):** Vanilla ES modules, Jinja2 templates, CSS custom property tokens, and a single vendored Cytoscape UMD bundle keep builds instant and auditable with zero Node runtime dependencies.
5. **Importing legacy `textAnalytics` runtime code:** Only data schemas and domain requirements were audited; the legacy folder remains untouched and strictly read-only.
