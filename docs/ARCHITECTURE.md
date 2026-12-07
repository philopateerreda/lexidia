# Architecture

## System overview

Lexidia is a synchronous, local-first FastAPI application backed by SQLite + FTS5, synchronous SQLAlchemy 2.0, Alembic batch migrations, Jinja2 templates, and vanilla JavaScript ES modules. All phases (**P0 through FINAL**) are complete without background worker brokers or frontend build steps.

```mermaid
flowchart LR
    UI["Browser UI (Jinja2 + BEM CSS + Vanilla ES Modules + Vendored Cytoscape)"]
    Routes["FastAPI Web & API Routes (thin validation + 1 service call)"]
    Services["Domain Services (dict, flashcards, vocab, chat, story, media, characters, images, faults, wordmap, phonetics)"]
    Bg["FastAPI BackgroundTasks (fresh SessionLocal + BEGIN IMMEDIATE)"]
    DB["SQLite WAL + FTS5 + Alembic (8 revisions)"]
    NLP["NLP Layer (spaCy en_core_web_md singleton, WordNet, cmudict, wordfreq)"]
    Vec["Normalized float32 Vector Matrix (data/cache/word_vectors.npz)"]
    LLM["LLMService (StrictUndefined Jinja prompts, Pydantic repair x1, Mock / OpenAI-compat)"]
    Img["ImageProvider (XML-escaped SVG Placeholder / OpenAI-compat + UUID disk cache)"]

    UI -->|"sole fetch() in core/api.js"| Routes
    Routes --> Services
    Routes -->|"after chat reply"| Bg
    Bg --> DB
    Bg --> LLM
    Services --> DB
    Services --> NLP
    Services --> Vec
    Services --> LLM
    Services --> Img
    Services -.->|"fsrs imported ONLY in flashcards/scheduler.py"| FSRS["fsrs 6.3.4"]
```

## Frozen layering boundaries

AST and gate checks enforce strict import direction:

- `web/` and `api/routes/` -> `services/` -> `models/`, `nlp/`, `llm/`
- Routes never import `sqlalchemy` or `backend.app.models`.
- Services never import `fastapi`, `backend.app.api`, or `backend.app.web`.
- NLP and LLM layers never import ORM models or `core/database.py`.
- `fsrs` is imported exclusively inside `backend/app/services/flashcards/scheduler.py`.

## Application lifecycle & concurrency

- `backend.app.main.create_app()` wires configuration (`core/config.py`), structured logging, synchronous SQLite engine (`WAL`, `foreign_keys=ON`, `busy_timeout=30000ms`), `LLMService`, `ImageProvider`, Jinja2 templates + globals (`app_version`, `llm_provider`, `youglish_enabled`, `image_provider`), static mounts (`/static/`, including vendored Cytoscape UMD), all 11 web routes + REST API routers, and sanitized error handlers.
- Lifespan initializes local data subdirectories, idempotently creates local user ID `1` (`local`) and the three built-in characters (`Maya`, `Julian`, `Elena`), and eagerly loads `en_core_web_md` unless `NLP_LAZY_LOAD=true`.
- Every SQLite write uses `write_transaction()`, issuing `BEGIN IMMEDIATE` with three jittered retries on SQLite lock contention. Network LLM/image calls finish **before** opening `write_transaction()`.
- P4a fault analysis runs post-response via `FastAPI BackgroundTasks`, opening its own independent `database.SessionLocal()` session and ending read snapshots prior to `BEGIN IMMEDIATE`.

## Core subsystems

1. **Dictionary & vocabulary spine:** Multi-format dictionary ingestion (Oxford CSV, Kaikki JSONL/JSONL.GZ streaming filtered by Zipf, generic/OPTED CSV, CEFR/IPA enrichment, and offline WordNet/cmudict starter) feeds `dictionary_entries` and external-content FTS5 (`dictionary_fts` triggers + rebuild). `user_words` acts as the single vocabulary spine linking due FSRS cards, sources, target flags, mastery weights, and selected image IDs.
2. **Spaced repetition & chat tracking:** All card states serialize/deserialize via `fsrs` 6.3.4 in `scheduler.py`. Chat sessions apply `nlp.analyzer.match_targets()` to update learner mastery and award cooldown-gated implicit `Good` reviews when learning words are used naturally in non-meta sentences.
3. **LLM orchestration & personas:** `PromptRenderer` validates templates under `StrictUndefined` wrapping external text in `<untrusted_text>`. `LLMService` resolves `fast` / `smart` model tiers, bounds outbound history to `CHAT_HISTORY_MESSAGES`, and performs at most one JSON repair pass (plus one story-correction retry when NLP detects missing target lemmas).
4. **Media & image caching:** Uploads enforce `.srt`/`.txt` extensions, `MAX_UPLOAD_MB`, defensive encoding fallback, cue cleaning, Krashen *i+1* scoring (`zipf` + `cefr`), and condensed chunk summarization (`MEDIA_SUMMARY_WORD_BUDGET`). Word illustrations key `(lemma, sha256(prompt))` to avoid duplicate generation and store files by UUID in `data/cache/images/`.
5. **Fast vector-backed Word Map:** `services/wordmap/` precomputes L2-normalized `float32` vectors for deck + top 15,000 dictionary words from `en_core_web_md`, caches them on disk (`data/cache/word_vectors.npz`) and in memory, and scores nearest neighbors with one vectorized `matrix @ vec` matrix multiply merged with WordNet edges and user context/chat co-occurrences inside an `(lemma, depth, max_nodes)` LRU cache.
6. **Phonetics & frontend safety:** Offline seeds (`data/seeds/phonetics/`) plus `cmudict` power grouped IPA charts, persistent `IPA` vs. `Simple symbols` toggles, word breakdowns, and symbol-match / minimal-pair drills (with Zipf-filtered 1-phoneme-diff expansion). Frontend ES modules disallow `fetch()` outside `core/api.js`, disallow `innerHTML` outside `renderMarked()` in `core/dom.js`, and prohibit inline styles, `onclick` attributes, and `console.log`.
