# Architecture

## P0 system shape

Lexidia is a synchronous FastAPI application backed by SQLAlchemy and SQLite. It is local-first and single-user, with no authentication and no required network service. P0 contains a health vertical slice and reusable NLP/core infrastructure, not learner-facing workflows.

```text
HTTP client
    |
    v
FastAPI API route (thin, synchronous)
    |
    v
System service / schema
    |
    +----> Core configuration and constants
    |
    +----> SQLAlchemy session -> SQLite (users only)

NLP callers -> TextAnalyzer -> spaCy singleton + wordfreq + text cleaning
NLTK WordNet and cmudict are verified local resources, not HTTP services.
```

## Application factory and lifecycle

`backend.app.main.create_app()` accepts optional `Settings`, configures logging and the database engine, creates the FastAPI application, mounts empty frontend static/template directories, registers the health router, and installs exception handlers. The module-level `app` supports `uvicorn backend.app.main:app`.

The lifespan ensures the six writable data directories, creates the default local user idempotently, optionally preloads spaCy, and records model readiness in application state. Shutdown disposes the database engine. Route handlers are synchronous `def` functions; lifespan and exception handlers are asynchronous only where the framework requires it.

`scripts/run_dev.py` applies Alembic migrations before Uvicorn starts. Tests and the smoke test also migrate explicitly; merely importing the application does not create tables.

## Layer boundaries

The gate enforces the following import restrictions:

- `api` and `web` cannot import SQLAlchemy or ORM models.
- `services` cannot import FastAPI, API routes, or web modules.
- `nlp` and future `llm` modules cannot import ORM models or database infrastructure.
- FSRS imports are confined to `backend/app/services/flashcards/scheduler.py`, which does not exist in P0.

The health route calls a system service and returns a Pydantic schema. The default-user service uses the core transaction abstraction. NLP is object-oriented and returns dataclasses, independent of HTTP and persistence.

## Core services

### Configuration

Pydantic Settings loads uppercase environment variables and `.env`, validates bounds, stores secrets as `SecretStr`, derives the project root from `Path(__file__).resolve()`, and defaults fast/smart model names to the primary model. `get_settings()` caches one process-wide instance. Test application factories can inject isolated settings instead.

### Persistence

A configurable synchronous engine/session factory applies SQLite pragmas on every connection. `UTCDateTime`, immediate write transactions, lock retries, and rollback behavior live in `core/database.py`. Alembic uses real model metadata and batch rendering.

### Errors and logging

A small domain exception hierarchy maps to stable HTTP status/code pairs. Domain, validation, and Starlette HTTP handlers emit one JSON error envelope. Standard logging configuration is idempotent; application modules do not use `print()`.

### NLP

A lock-protected singleton loads the configured spaCy model once per process. Missing-model errors direct the operator to `python scripts/setup_nlp_data.py`. Text cleaning decodes HTML entities, normalizes quotes, removes zero-width characters, and folds whitespace; it is not represented as an HTML sanitizer.

`TextAnalyzer` filters entity spans, excluded proper/auxiliary POS, stop words, punctuation, whitespace, numeric/non-alphabetic tokens, and short tokens. It groups by lowercase lemma and POS, preserves sorted surface forms and first context sentence, counts occurrences, and obtains Zipf frequency from `wordfreq`. Results are ordered by descending count, then lemma and POS. Single-word and phrase lemmatization helpers use the same real spaCy pipeline.

No forbidden ranking, difficulty, scheduling, similarity, or other future-phase algorithm is hand-written. FSRS is pinned and its installed API was inspected, but no P0 module imports or uses it.

## Operational tooling

Windows command scripts re-execute once through `.venv\Scripts\python.exe`; non-Windows environments use their active interpreter, which keeps Docker and CI portable. The gate aggregates static violations and lint/format/test command failures. The smoke test uses an isolated temporary SQLite database, a free loopback port, finite health polling, and unconditional subprocess termination and directory cleanup.

The optional legacy importer opens its source SQLite database read-only. It is a migration utility for an existing frozen target schema, not a reason to add later-phase ORM tables to P0.

## Container

The Python 3.12 slim image installs pinned dependencies and NLP resources, runs as non-root, stores mutable state under `/app/data`, exposes a healthcheck, and starts through the standard migration-aware launcher without reload. Compose publishes only to host loopback and uses a named data volume.
