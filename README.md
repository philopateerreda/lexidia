# Lexidia

Lexidia is a local-first, single-user English-learning application. **P0, P1a, and P1b are implemented and verified.** The current application includes the foundation, a real offline dictionary, full-text search, vocabulary deck management, FSRS review, persistent mock/OpenAI-compatible chat, and NLP-validated story generation with a responsive Jinja2/vanilla-JavaScript interface. Calibration, media import, suggestions, characters, and all other P2a+ features remain intentionally absent.

## Requirements

- Python 3.11 or 3.12 for local development (the container uses Python 3.12).
- Windows, Linux, or macOS. Command helpers automatically re-execute through the Windows `.venv`; on other platforms they use the active interpreter.
- Approximately 1 GB of free disk space for Python packages, the spaCy medium English model, and lexical data.
- Docker is optional.

## Setup

From the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
python scripts/setup_nlp_data.py
Copy-Item .env.example .env
python scripts/build_starter_dictionary.py
```

`setup_nlp_data.py` installs `en_core_web_md` when needed, downloads WordNet into `data/cache/nltk_data`, and verifies spaCy vectors, WordNet lookups, and cmudict pronunciations. Model installation is the only setup step that may need network access.

With no files in `data/raw/`, the starter builder creates 2,000 real WordNet definitions for common WordNet lemmas, with cmudict-derived IPA, `wordfreq` Zipf scores, and explicitly approximate CEFR bands. It also imports supported raw datasets when present. Repeating it is idempotent. The generated SQLite database is local runtime state and is ignored by Git.

Edit `.env` for local paths or provider settings. Defaults use the deterministic offline mock LLM provider and `data/db/lexidia.db`. For an OpenAI-compatible server, set `LLM_PROVIDER=openai_compatible`, `LLM_BASE_URL`, optional `LLM_API_KEY`, and the primary or fast/smart models; timeout, token limit, and chat history are also configurable. `.env`, `.venv`, databases, backups, uploads, raw datasets, and caches are ignored by Git. Do not commit API keys.

## Run

```powershell
python scripts/run_dev.py
```

The launcher applies migrations and starts Uvicorn on `127.0.0.1` by default. Open <http://127.0.0.1:8000/dictionary>. API documentation is at <http://127.0.0.1:8000/docs>. Do not expose this single-user, unauthenticated application publicly.

The supported workflows are:

- **Dictionary:** live ranked search, single-word and phrase lookup, definitions, examples, collocations, IPA, approximate/source CEFR labels, and Add/In-deck state.
- **Review:** due-only learning cards, cloze context, Space to reveal, keys 1–4 for Again/Hard/Good/Easy, real FSRS interval previews, progress, and UTC-day new-card limits.
- **Words:** text/status filters, pagination, status changes, ignore, and permanent removal.
- **Chat:** free-chat sessions, complete persisted threads, bounded provider history, Enter/Shift+Enter composer behavior, typing/error/retry states, and provider/model metadata.
- **Stories:** genre and word-count controls, automatic due/low-mastery selection or an explicit learning-word picker, marked output, one correction attempt, and truthful found/missing feedback.
- Double-click a word or select one to three words to open the shared lookup modal, including inside definitions, chat, and stories. Chat/story captures preserve sentence context and provenance.

## Dictionary imports

```powershell
python scripts/import_dictionary.py D:\path\oxford.csv --format auto
python scripts/import_dictionary.py D:\path\kaikki.jsonl.gz --format kaikki --minimum-zipf 2.0
python scripts/import_dictionary.py D:\path\dictionary.csv --format generic
python scripts/enrich_cefr.py D:\path\cefr.csv
python scripts/enrich_ipa.py D:\path\ipa.csv
python scripts/build_starter_dictionary.py --include-starter
```

CSV schemas are auto-detected. Kaikki JSONL and gzip JSONL are streamed and filtered. Dictionary inserts are trimmed, deduplicated by lowercase headword plus definition, Zipf-enriched, chunked, and followed by a safe FTS5 rebuild. CEFR and IPA enrichment update existing definitions idempotently.

## Verification

```powershell
python scripts/migrate.py
python scripts/check_gate.py --phase P1b
python scripts/smoke_test.py --phase P1b
python scripts/backup_db.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
```

The gate checks layout, Python size/hygiene/signatures, architectural layering, FSRS import confinement, frontend banned constructs, Ruff lint/format, and all 90 tests. The finite smoke test owns and terminates its Uvicorn subprocess; it verifies all five pages, dictionary/vocabulary/review regressions, persistent chat, marked/NLP-validated stories, exact OpenAPI scope, and later-route 404s against isolated seeded data with real spaCy and FSRS.

## Project layout

- `backend/app/core`: settings, constants, SQLite transactions, logging, errors, and dependencies.
- `backend/app/models` and `backend/migrations`: users, dictionary, vocabulary, review logs, chat, FTS5, and three Alembic revisions.
- `backend/app/services/dictionary`: source detection, streaming importers, starter generation, enrichment, storage, and search.
- `backend/app/services/flashcards`: real `fsrs` adapter and deck scheduling; no handwritten SRS algorithm.
- `backend/app/services/chat` and `backend/app/services/story`: prompt/history orchestration, atomic exchanges, deck selection, and target validation.
- `backend/app/llm`: frozen provider interface, synchronous OpenAI-compatible/mock providers, strict prompts, and validated completion service.
- `backend/app/nlp`: process-wide spaCy, text analysis, frequency, and pronunciation.
- `frontend`: Jinja templates, token-based BEM CSS, and vanilla JavaScript ES modules.
- `scripts`: setup, migration, launch, import, backup, gate, and bounded smoke tools.
- `tests`: offline unit and integration coverage using real local lexical resources.
- `docs`: architecture, API, data model, decisions, QA, progress, and phase reports.
- `data`: generated local state; runtime data is not committed.

See [API](docs/API.md), [Architecture](docs/ARCHITECTURE.md), [Data model](docs/DATA_MODEL.md), [Manual QA](docs/MANUAL_QA.md), [Decisions](docs/DECISIONS.md), [Progress](docs/PROGRESS.md), and the [P1b report](docs/reports/P1b.md).

## Docker

```powershell
docker compose config
docker compose up --build
```

The image runs as non-root and Compose publishes only on host loopback at `127.0.0.1:8000`. Docker runtime remains unverified on the current Windows host because its Linux daemon is unavailable.

## License

Code is MIT licensed. See `LICENSE` and `THIRD_PARTY_NOTICES.md` for dependency, model, and lexical-data notices.
