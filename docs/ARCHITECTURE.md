# Architecture

## Current system shape

Lexidia is a synchronous FastAPI application backed by SQLAlchemy 2.0 and SQLite. It is local-first and single-user, with no authentication and no required network service. P1b adds the full synchronous LLM abstraction, persistent free chat, and NLP-validated story generation while retaining the verified P0/P1a dictionary, vocabulary, and FSRS workflows.

```text
Browser (Jinja2 HTML + BEM CSS + vanilla ES modules)
    |
    v
FastAPI API/web route (thin, synchronous)
    |
    v
Dictionary / words / flashcard / chat / story service
    |
    +----> SQLAlchemy session -> SQLite + FTS5
    +----> NLP singleton -> spaCy / WordNet / cmudict / wordfreq
    +----> scheduler.py -> pinned fsrs 6.3.4
    +----> LLMService -> PromptRenderer -> mock or synchronous OpenAI-compatible provider

Raw CSV / streamed JSONL(.gz)
    -> schema detection and normalization
    -> chunked idempotent dictionary writes
    -> trigger-synchronized / rebuilt FTS5
```

Dependency direction remains `web/` and `api/routes/` -> `services/` -> `models/`, `nlp/`, and `llm/`. Routes do not import SQLAlchemy or ORM models. Services do not import FastAPI or routes. NLP modules do not import persistence.

## Application lifecycle

`backend.app.main.create_app()` accepts optional `Settings` and an optional injected `LLMProvider`, configures logging and the database engine, mounts `frontend/static`, initializes Jinja2, registers health/dictionary/words/review/chat/story APIs and implemented web pages, and installs common error handlers. It stores one `LLMService` on application state. `/dev/styleguide` is registered only for `ENV=dev`.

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

## LLM, chat, and stories

`llm/providers/base.py` freezes the synchronous `LLMProvider.chat(...)` interface. `OpenAICompatProvider` uses `httpx.Client` to call `{LLM_BASE_URL}/chat/completions`, applies model/temperature/token/JSON options, optionally sends a bearer key, and maps timeouts, transport failures, non-200 responses, and malformed payloads to credential-safe `ExternalServiceError` messages. `MockLLMProvider` is deterministic and offline. Provider tests use `httpx.MockTransport`, not real network calls.

`PromptRenderer` uses Jinja2 `StrictUndefined` and packaged templates with purpose/input/output headers. Chat and story inputs are delimited as untrusted. `LLMService` resolves fast/smart model tiers, applies configured token and history limits, validates structured responses with Pydantic, and permits exactly one repair request after malformed JSON or schema validation failure. Transport/provider errors propagate rather than being mislabeled as JSON errors.

Chat builds a system message plus bounded history and the current learner message. The provider call occurs before `BEGIN IMMEDIATE`; successful user/assistant rows are then written atomically, while failed calls persist neither. The full thread remains in SQLite, but outbound history retains the system message and only the newest `CHAT_HISTORY_MESSAGES` entries.

Stories use selected owned learning words and smart-tier validated JSON. Automatic selection prioritizes due and low-mastery rows; explicit IDs preserve request order. Real spaCy lemmas and phrase n-grams validate targets in the actual returned prose. One correction request is allowed when targets are missing, and final `found`/`missing` always describe the returned story. Stories are response data, not a new P1b table.

## Frontend architecture

The shell has a 248px fixed sidebar, centered maximum-920px content, and a top bar/menu below 800px. Frozen light/dark tokens live in `base/tokens.css`; other CSS uses variables, BEM classes, visible focus, reduced-motion handling, and responsive layouts. A tiny head script restores theme before paint; it is the only inline JavaScript. Static references carry the application version.

Reusable component CSS covers buttons, icon buttons, inputs, cards, chips, badges, native-dialog modals, toasts, tabs, spinner/skeleton, empty states, chat bubbles, and progress bars. P1b page CSS uses those components for responsive chat sessions/composer/thread and story controls/picker/output. The chat textarea uses native `field-sizing: content` with a bounded height.

JavaScript boundaries are strict:

- `core/api.js` is the only module calling `fetch()` and maps non-2xx responses to safe errors.
- `core/dom.js` creates/clears DOM nodes and contains the only `innerHTML`, inside `renderMarked()`, which escapes first and converts only `**text**` to `<strong>`.
- User and dictionary text otherwise enters the DOM through `textContent`/text nodes. There are no `onclick` attributes, `console.log`, inline styles, or raw HTML rendering.
- `wordCapture.js` handles double-click and 1–3-word mouseup selections and opens the shared modal. Chat/story roots supply sentence context, provenance, and source reference IDs.
- `wordModal.js` manages loading/error/content and Add/In-deck states; capture remains active inside definitions for recursive lookup. Adds retain chat/story source and context through retries.
- Page modules implement live dictionary search, keyboard review, vocabulary lifecycle operations, chat session/thread/composer/retry behavior, and story selection/generation/validation feedback.

Chat sends with Enter, inserts a newline with Shift+Enter, and ignores composition events. It appends the POST's persisted exchange directly so a later rendering failure cannot induce a duplicate retry. Story targets and assistant output use escaped `renderMarked()` and remain capture-able. Toast, lookup-chip, and modal behavior uses native DOM APIs. Browser speech and later-phase controls are not introduced.

## Core infrastructure

Settings come only from `core/config.py`; tunables come from `core/constants.py`. `DAILY_NEW_CARD_LIMIT` defaults to 20 and `CHAT_HISTORY_MESSAGES` to 20. LLM URL, credentials, primary/fast/smart models, timeout, and token limit are Settings; fast/smart default to the primary model. Secrets use `SecretStr` and are not returned by any API.

SQLite uses WAL, foreign keys, NORMAL synchronization, a 30-second busy timeout, immediate writes, and jittered retries. `UTCDateTime` preserves aware UTC values at application boundaries. Standard logging is configured once; application code contains no `print()` or silent broad exception handler.

The spaCy medium pipeline is a guarded process singleton. Pronunciation caching prevents rebuilding the full cmudict mapping per word. These optimizations do not alter lexical content.

## Verification and operations

The gate performs root-layout, AST size/hygiene/signature, layering, FSRS confinement, frontend banned-pattern, Ruff lint/format, and pytest checks. Frontend source tests additionally verify that relative ES-module imports resolve, fetch is confined, and capture/review keyboard contracts remain present.

`scripts/smoke_test.py --phase P1b` creates an isolated migrated database, seeds real fixture definitions, starts Uvicorn on a free loopback port with the deterministic mock provider, polls health for at most 60 seconds, and exercises all five pages, old/new static assets, search/lookup, vocabulary/review regression flows, chat create/list/message/detail, automatic and explicit marked stories with NLP results, exact OpenAPI scope, and later-route 404s. `finally` blocks terminate/kill the child and remove temporary state.

The legacy tree remains read-only. Docker still runs as non-root with loopback-only Compose publication. Current-host Docker runtime and interactive browser rendering are reported separately from automated HTTP verification.
