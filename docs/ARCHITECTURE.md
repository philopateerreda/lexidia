# Architecture

## Current system shape

Lexidia is a synchronous FastAPI application backed by SQLAlchemy 2.0 and SQLite. It is local-first and single-user, with no authentication and no required network service. P1a adds dictionary, vocabulary, and FSRS workflows while retaining the verified P0 core.

```text
Browser (Jinja2 HTML + BEM CSS + vanilla ES modules)
    |
    v
FastAPI API/web route (thin, synchronous)
    |
    v
Dictionary / words / flashcard service
    |
    +----> SQLAlchemy session -> SQLite + FTS5
    +----> NLP singleton -> spaCy / WordNet / cmudict / wordfreq
    +----> scheduler.py -> pinned fsrs 6.3.4

Raw CSV / streamed JSONL(.gz)
    -> schema detection and normalization
    -> chunked idempotent dictionary writes
    -> trigger-synchronized / rebuilt FTS5
```

Dependency direction remains `web/` and `api/routes/` -> `services/` -> `models/`, `nlp/`, and `llm/`. Routes do not import SQLAlchemy or ORM models. Services do not import FastAPI or routes. NLP modules do not import persistence.

## Application lifecycle

`backend.app.main.create_app()` accepts optional `Settings`, configures logging and the database engine, mounts `frontend/static`, initializes Jinja2, registers health/dictionary/words/review APIs and implemented web pages, and installs common error handlers. `/dev/styleguide` is registered only for `ENV=dev`.

The lifespan creates writable data directories, ensures default user ID `1`, optionally preloads spaCy, and records readiness. Shutdown disposes the engine. Handlers use synchronous `def`; only framework-required lifespan callbacks are asynchronous.

`scripts/run_dev.py` migrates before launch. Tests and smoke runs also migrate explicitly; importing the application does not create tables.

## Dictionary ingestion

`services/dictionary/importer.py` selects Oxford-like CSV, generic/OPTED CSV, Kaikki JSONL/JSONL.GZ, or CEFR enrichment. Suffix and header detection is separated from record parsing.

- `records.py` trims values, validates CEFR, normalizes collocations, and fills missing Zipf scores through `wordfreq`.
- `sources.py` detects aliases, streams CSV rows and gzip/plain Kaikki lines, skips malformed/non-English/low-frequency records, and maps source schemas to neutral records.
- `storage.py` performs 500-row SQLite upsert batches using unique `(headword_lower, definition)`, then rebuilds external-content FTS5. Repeated imports insert zero duplicates.
- `enrichment.py` applies normalized CEFR/IPA updates to existing definitions; update triggers keep FTS synchronized.
- `starter.py` imports actual supported files under `data/raw/`. If none exist (or starter inclusion is forced), it chooses frequent alphabetic WordNet lemmas with packaged cmudict entries, uses real WordNet glosses/examples and Zipf values, converts ARPABET to IPA, and labels frequency-band CEFR as approximate through source metadata.

Missing external datasets never block fixture tests or the real offline starter. The builder uses local installed data only; it does not invent definitions or call an LLM.

## Search and lookup

Search constructs a bounded, quoted FTS5 prefix expression from alphanumeric tokens. SQL ranks exact/prefix headwords first, then CEFR and Zipf, with `bm25` relevance. ORM hydration preserves JSON types.

Lookup normalizes one word with the shared spaCy pipeline and phrases with `normalize_phrase()`, then falls back to the lowercase surface form. It returns dictionary definitions and deck metadata in one service call. Empty lookups are honest `found=false` responses.

## Vocabulary and real FSRS

`user_words` is the vocabulary spine. Adding a normalized lemma is idempotent and initializes a card due immediately. Only learning rows enter reviews. Status changes and removal do not create replacement scheduling logic.

`backend/app/services/flashcards/scheduler.py` is the **only** module that imports `fsrs`. It uses the installed 6.3.4 API:

- `Card(due=...)` for a new card.
- `Card.to_json()` / `Card.from_json()` for persistence.
- `Scheduler(enable_fuzzing=False).review_card(...)` for all rating results and interval previews.
- `Rating` values 1–4 for Again/Hard/Good/Easy.

`deck.py` persists returned serialized state, due/state/last-review fields, and one review log. Each preview schedules an isolated deserialized copy. Daily new-card allowance is based on first reviews within the current UTC day; previously studied due cards are not blocked.

## Frontend architecture

The shell has a 248px fixed sidebar, centered maximum-920px content, and a top bar/menu below 800px. Frozen light/dark tokens live in `base/tokens.css`; other CSS uses variables, BEM classes, visible focus, reduced-motion handling, and responsive layouts. A tiny head script restores theme before paint; it is the only inline JavaScript. Static references carry the application version.

Reusable component CSS covers buttons, icon buttons, inputs, cards, chips, badges, native-dialog modals, toasts, tabs, spinner/skeleton, empty states, chat bubbles, and progress bars. Chat-bubble styling is design-system preparation only; no chat page or route exists.

JavaScript boundaries are strict:

- `core/api.js` is the only module calling `fetch()` and maps non-2xx responses to safe errors.
- `core/dom.js` creates/clears DOM nodes and contains the only `innerHTML`, inside `renderMarked()`, which escapes first and converts only `**text**` to `<strong>`.
- User and dictionary text otherwise enters the DOM through `textContent`/text nodes. There are no `onclick` attributes, `console.log`, inline styles, or raw HTML rendering.
- `wordCapture.js` handles double-click and 1–3-word mouseup selections and opens the shared modal.
- `wordModal.js` manages loading/error/content and Add/In-deck states; capture remains active inside definitions for recursive lookup.
- Page modules implement live dictionary search, keyboard review, and vocabulary filtering/pagination/lifecycle operations.

Toast, lookup-chip, and modal behavior uses native DOM APIs. Browser speech, LLM chat, stories, and later-phase controls are not introduced.

## Core infrastructure

Settings come only from `core/config.py`; tunables come from `core/constants.py`. `DAILY_NEW_CARD_LIMIT` defaults to 20. Secrets use `SecretStr` and are not returned by any API.

SQLite uses WAL, foreign keys, NORMAL synchronization, a 30-second busy timeout, immediate writes, and jittered retries. `UTCDateTime` preserves aware UTC values at application boundaries. Standard logging is configured once; application code contains no `print()` or silent broad exception handler.

The spaCy medium pipeline is a guarded process singleton. Pronunciation caching prevents rebuilding the full cmudict mapping per word. These optimizations do not alter lexical content.

## Verification and operations

The gate performs root-layout, AST size/hygiene/signature, layering, FSRS confinement, frontend banned-pattern, Ruff lint/format, and pytest checks. Frontend source tests additionally verify that relative ES-module imports resolve, fetch is confined, and capture/review keyboard contracts remain present.

`scripts/smoke_test.py --phase P1a` creates an isolated migrated database, seeds two real fixture definitions, starts Uvicorn on a free loopback port, polls health for at most 60 seconds, and exercises pages, static assets, search/lookup, add/list/due/review/stats/status/ignore/delete, exact OpenAPI scope, and future-route 404s. `finally` blocks terminate/kill the child and remove temporary state.

The legacy tree remains read-only. Docker still runs as non-root with loopback-only Compose publication. Current-host Docker runtime and interactive browser rendering are reported separately from automated HTTP verification.
