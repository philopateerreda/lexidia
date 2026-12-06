# Backend, NLP, database, and LLM rules

- Follow `docs/BUILD_SPEC.md`, especially A2-A8 and the active phase. Use synchronous `def` FastAPI handlers and synchronous SQLAlchemy/httpx only.
- Configuration comes exclusively from `core/config.py` Settings and tunables from `core/constants.py`; do not scatter environment reads, URLs, paths, model names, or secrets.
- Routes validate Pydantic input, invoke one service function, and return a schema or template. They must not import SQLAlchemy or ORM models.
- Services receive Session and collaborators explicitly and never import FastAPI, API routes, or web routes.
- NLP and LLM packages are independent of ORM models and `core/database.py`.
- SQLite uses WAL, foreign keys, NORMAL synchronization, a 30000 ms busy timeout, and `check_same_thread=False`. Alembic uses `render_as_batch=True`; each schema-changing phase gets a migration.
- Use the shared UTCDateTime decorator. Background writes open a new session and use `write_transaction()` with BEGIN IMMEDIATE plus three jittered lock retries.
- Only `services/flashcards/scheduler.py` imports the PyPI `fsrs` package. Inspect installed APIs before use and serialize cards with the library itself.
- spaCy `en_core_web_md` is a process singleton. WordNet relations use `nltk.corpus.wordnet`; pronunciation uses `cmudict`; frequency uses `wordfreq`.
- Word-map vector similarity uses normalized float32 NumPy arrays and one matrix-vector product per query, cached in memory and on disk.
- Providers implement the frozen synchronous LLM interface. OpenAI-compatible requests map timeout, HTTP, and malformed-response errors to ExternalServiceError and never reveal credentials.
- MockLLMProvider is deterministic, offline, and returns valid task-specific JSON. Prompt templates use StrictUndefined, include purpose/input/output headers, wrap untrusted text in `<untrusted_text>` delimiters, and have rendering tests.
- Structured output is Pydantic-validated with exactly one repair retry. Cap chat history and never invoke an LLM in a loop over many items.
- Importers stream where appropriate, auto-detect documented schemas, deduplicate idempotently, and rebuild FTS5 safely. Missing external datasets never block fixture tests or starter-data generation.
- Upload only SRT/TXT within MAX_UPLOAD_MB; store using UUID names and decode UTF-8, UTF-8-SIG, or Latin-1 defensively.
- Application logging uses standard logging configured once. No print calls, silent broad exception handling, fabricated results, or handwritten SRS algorithms.
