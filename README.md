# Lexidia

Lexidia is a local-first, single-user language-learning application. This repository currently implements **P0 only**: the application foundation, health API, local database migration, NLP primitives, quality gate, backups, and operational tooling. Dictionary, vocabulary, flashcard, import, chat, and other learner-facing features belong to later phases and are intentionally absent.

## Requirements

- Python 3.11 or newer for local development (the container uses Python 3.12).
- Windows, Linux, or macOS. The command helpers automatically re-execute through the Windows `.venv`; on other platforms they use the active interpreter.
- Approximately 1 GB of free disk space for Python packages, the spaCy medium English model, and lexical data.
- Docker is optional for local development.

## Setup

From the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
python scripts/setup_nlp_data.py
Copy-Item .env.example .env
```

`setup_nlp_data.py` installs `en_core_web_md` when needed, downloads WordNet into `data/cache/nltk_data`, and verifies spaCy vectors, WordNet lookups, and cmudict pronunciations. It is safe to run repeatedly. The model install is the only setup step that may need network access; application tests and the mock provider make no external LLM calls.

Edit `.env` for local paths or provider settings. The defaults use the mock LLM provider and a SQLite database at `data/db/lexidia.db`. `.env`, `.venv`, databases, backups, uploads, and caches are ignored by Git.

## Run

The supported development launch command is:

```powershell
python scripts/run_dev.py
```

On Windows, this and the other `python scripts/...` commands switch to `.venv\Scripts\python.exe` once, using a recursion sentinel. The launcher applies migrations and starts Uvicorn. Development mode enables reload by default; use `--no-reload` for a single-process server. Do not use the launcher for the automated smoke test: that script manages and terminates its own subprocess server on a free port.

Open <http://127.0.0.1:8000/api/health> or <http://127.0.0.1:8000/docs>. There is deliberately no P0 home page.

Useful commands:

```powershell
python scripts/migrate.py
python scripts/backup_db.py
python scripts/check_gate.py --phase P0
python scripts/smoke_test.py --phase P0
python scripts/run_dev.py --help
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
```

The migration command accepts `--database-url` and `--revision`; the backup command accepts `--database-url` and `--output`. Backups use SQLite's online backup API and are checked with `PRAGMA integrity_check`.

## Docker

```powershell
docker compose config
docker compose up --build
```

The image runs as a non-root user, downloads the medium spaCy model and WordNet during build, exposes a healthcheck, and starts with reload disabled. Compose stores `data` in a named volume and publishes the container only on host loopback at `127.0.0.1:8000`.

## Project layout

- `backend/app/core`: settings, constants, database, logging, errors, and dependencies.
- `backend/app/models` and `backend/migrations`: the P0 `users` model and Alembic migration.
- `backend/app/nlp`: process-wide spaCy engine, text cleaning, word frequency, and lemma analysis.
- `backend/app/api`, `services`, and `schemas`: the health vertical slice.
- `scripts`: setup, migration, launch, backup, gate, smoke, audit, and optional legacy-import tools.
- `tests`: offline unit and integration tests; NLP tests use the real installed resources.
- `docs`: architecture, API, data model, decisions, QA, progress, phase reports, and the exhaustive legacy audit.
- `data`: generated local state, including all lint/test caches under `data/cache`.

## Verification and documentation

The P0 gate checks root layout, required files, Python AST constraints, type annotations, public docstrings, layering, FSRS confinement, frontend banned patterns, Ruff lint/format, and the full test suite. The smoke test starts Uvicorn in a subprocess, polls health for at most 60 seconds, checks the exact health-only OpenAPI surface and future-route 404s, and always terminates and cleans up the child.

See [API](docs/API.md), [Architecture](docs/ARCHITECTURE.md), [Data model](docs/DATA_MODEL.md), [Manual QA](docs/MANUAL_QA.md), [Decisions](docs/DECISIONS.md), [Progress](docs/PROGRESS.md), and the [P0 report](docs/reports/P0.md).

## License

Code is MIT licensed. See `LICENSE` and `THIRD_PARTY_NOTICES.md` for dependency, model, and lexical-data notices.
