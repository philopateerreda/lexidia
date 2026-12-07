# Lexidia

Lexidia is a local-first, single-user English vocabulary and conversation trainer built with FastAPI, synchronous SQLAlchemy 2.0, SQLite + FTS5, Alembic, spaCy, NLTK WordNet, CMUdict, FSRS, Jinja2, and vanilla JavaScript ES modules.

All implementation phases (**P0 through P4c and FINAL**) are complete and verified.

## Quick start (Windows PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
python scripts/setup_nlp_data.py
Copy-Item .env.example .env
python scripts/build_starter_dictionary.py
python scripts/seed_dev_data.py
python scripts/run_dev.py
```

Open **http://127.0.0.1:8000/dictionary** (Swagger API docs at **http://127.0.0.1:8000/docs**).

- `scripts/setup_nlp_data.py` installs/verifies `en_core_web_md`, downloads WordNet into `data/cache/nltk_data/`, and verifies `cmudict` + `wordfreq`.
- `scripts/build_starter_dictionary.py` creates 2,000 real offline WordNet definitions with CMUdict IPA, Zipf scores, and approximate frequency-band CEFR labels when `data/raw/` is empty, and also ingests supported raw datasets automatically.
- `scripts/seed_dev_data.py` idempotently seeds clearly labeled `[Demo]` deck cards, a sample chat, a public-domain text import excerpt, sample fault logs, and one unlocked milestone.

## Implemented workflows

- **Dictionary (`/dictionary`):** Ranked FTS5 prefix search, spaCy lemma & multi-word phrase lookup, collocations, IPA, CEFR/approximate indicators, and click-to-save cards.
- **Word Modal v4 (global via card click or 1–3 word selection):** Five keyboard-accessible tabs (`Definition` with Synonym Contrast & Picture It insights, `Context` with provenance sentence, `Watch` with `YOUGLISH_ENABLED`-gated clips + external fallback, `Image` with editable prompt & UUID SVG/PNG cache, and `Related` compact Cytoscape graph).
- **Review (`/review`):** Real `fsrs` 6.3.4 cloze cards (`Space` reveal, keys `1`–`4` for Again/Hard/Good/Easy), interval previews, and UTC-day new-card limits.
- **Words (`/words`):** Searchable/filterable vocabulary spine, learning/known/ignored status control, target pinning (`is_target`), mastery progress bars, and deletion.
- **Calibration (`/calibration`):** Interactive A2–C2 reading passages with clickable tokens, live word capture, and honest approximate CEFR band assessment.
- **Chat (`/chat`):** Persistent conversations, built-in & custom persona selection, target-usage tracking, cooldown-gated implicit FSRS `Good` credit, compact word-suggestion strip, media-grounded mode, and browser TTS voice playback.
- **Stories (`/stories`):** Smart-tier stories woven around due/low-mastery or custom-picked deck words with spaCy validation and one automated correction retry.
- **Import (`/media`):** `.srt` / `.txt` upload with cue cleaning, Krashen *i+1* Zipf/CEFR word ranking, Top-25 deck import, and condensed smart-tier theme/synopsis summaries.
- **Characters (`/characters`):** Three protected built-in AI personas (`Maya`, `Julian`, `Elena`) plus custom character CRUD and browser Web Speech voice previews.
- **Faults (`/faults`):** Silent background chat error analysis (`FastAPI BackgroundTasks`), recurring categories (`11` fixed classes), mastery penalty for matched words, 15-turn clean-streak milestones, and personalized `fix_sentence` + `choose_correct` drills.
- **Word Map (`/wordmap`):** Vector-backed interactive graph (`Cytoscape.js` 3.30.2 vendored locally) merging WordNet relations, learner context/chat co-occurrence, and normalized `float32` `matrix @ vec` cosine similarity (`data/cache/word_vectors.npz`).
- **Phonetics (`/phonetics`):** Grouped General American IPA chart, persistent `IPA` vs. `Simple symbols` toggle, CMUdict word breakdown, minimal pairs + symbol match drills (with optional Zipf-filtered 1-phoneme-diff expansion), and Web Speech TTS playback (microphone pronunciation scoring is intentionally out of scope).

## Importing optional Kaggle & Kaikki datasets (`data/raw/`)

All external datasets are optional and never bundled in Git. Drop supported files into `data/raw/` and run the corresponding script(s):

1. **Oxford Vocabulary with IPA & Collocations (`oxford-english-vocabulary-with-ipa-and-collocations`)**
   Place the CSV in `data/raw/` (e.g., `data/raw/oxford_vocabulary.csv`) and run:
   ```powershell
   python scripts/import_dictionary.py data/raw/oxford_vocabulary.csv --format oxford
   python scripts/enrich_ipa.py data/raw/oxford_vocabulary.csv
   ```
2. **10,000 English Words CEFR-Labelled (`10-000-english-words-cerf-labelled`)**
   Place the CSV in `data/raw/` (e.g., `data/raw/cefr_words.csv`) and enrich existing dictionary entries idempotently:
   ```powershell
   python scripts/enrich_cefr.py data/raw/cefr_words.csv
   ```
3. **Kaikki / Wiktionary JSONL / JSONL.GZ**
   Place `raw-wiktextract-data.jsonl.gz` in `data/raw/` and stream-filter English entries by Zipf frequency:
   ```powershell
   python scripts/import_dictionary.py data/raw/raw-wiktextract-data.jsonl.gz --format kaikki --minimum-zipf 2.0
   ```
4. **CEFR-Levelled English Texts (`cefr-levelled-english-texts`)**
   Save the CSV (with `text` and `label`/`cefr` columns) locally and load extra reading calibration passages using `backend.app.services.vocab.calibration_passages.import_calibration_texts_csv(path)` or drop dictionary CSVs into `data/raw/` before running `python scripts/build_starter_dictionary.py`.

Re-running any importer is idempotent; definition records deduplicate on `(headword_lower, definition)` and trigger/rebuild SQLite FTS5 automatically.

## Environment configuration (`.env`)

Copy `.env.example` to `.env`. Defaults run 100% offline with deterministic mock LLM and SVG placeholder images.

| Variable | Default | Purpose |
|---|---|---|
| `ENV` | `dev` | Application environment (`dev` enables `/dev/styleguide`; `test`/`prod` disable it). |
| `HOST` | `127.0.0.1` | Bind host for `scripts/run_dev.py` (keep loopback-only). |
| `PORT` | `8000` | Listen port for Uvicorn. |
| `DATABASE_URL` | `sqlite:///.../data/db/lexidia.db` | Synchronous SQLAlchemy SQLite database URL. |
| `DATA_DIR` | `.../data` | Root directory for DB, NLTK cache, image cache, vector `.npz`, and uploads. |
| `LLM_PROVIDER` | `mock` | `mock` (offline deterministic) or `openai_compatible`. |
| `LLM_BASE_URL` | `http://127.0.0.1:11434/v1` | OpenAI-compatible API base URL (Ollama, LM Studio, vLLM, OpenAI, etc.). |
| `LLM_API_KEY` | *(empty)* | Optional bearer secret (`SecretStr`, never logged or returned). |
| `LLM_MODEL` | `mock` | Default model identifier. |
| `LLM_FAST_MODEL` | *(falls back to `LLM_MODEL`)* | Optional fast-tier model (chat, suggestions, fault judge, drill choices). |
| `LLM_SMART_MODEL` | *(falls back to `LLM_MODEL`)* | Optional smart-tier model (stories, summaries, fault analysis, contrasts, scenes). |
| `LLM_TIMEOUT_SECONDS` | `60` | HTTP client timeout in seconds. |
| `LLM_MAX_TOKENS` | `512` | Max tokens per completion. |
| `IMAGE_PROVIDER` | `placeholder` | `placeholder` (offline SVG cue) or `openai_compat` (`/images/generations`). |
| `IMAGE_BASE_URL` | *(empty)* | Base URL for `openai_compat` image backend. |
| `IMAGE_API_KEY` | *(empty)* | Optional image bearer secret (`SecretStr`). |
| `IMAGE_MODEL` | *(empty)* | Optional remote image model identifier. |
| `SPACY_MODEL` | `en_core_web_md` | spaCy English pipeline with medium word vectors. |
| `NLP_LAZY_LOAD` | `false` | Defer spaCy loading until first request when `true`. |
| `MAX_UPLOAD_MB` | `5` | Maximum upload size for `.srt` / `.txt` media imports. |
| `YOUGLISH_ENABLED` | `true` | Enable in-modal YouGlish widget on the Watch tab (external link always stays active). |
| `DAILY_NEW_CARD_LIMIT` | `20` | Daily FSRS new cards allowance counted from UTC-midnight first reviews. |
| `CHAT_HISTORY_MESSAGES` | `20` | Maximum recent chat messages included in outbound LLM context. |
| `TARGET_WORD_LIMIT` | `20` | Maximum simultaneous pinned chat target words. |
| `MASTERY_GAIN` | `0.25` | Incremental mastery gain when a learning word is used naturally in chat. |
| `IMPLICIT_REVIEW_COOLDOWN_HOURS` | `12` | Minimum hours between implicit `Good` FSRS reviews from chat usage. |
| `MEDIA_SUMMARY_WORD_BUDGET` | `1200` | Condensed transcript word budget fed into smart-tier media summaries. |

## Security & privacy notes

- **Local single-user design:** No authentication is built; always bind on `127.0.0.1` and never expose Lexidia directly to untrusted networks.
- **Prompt injection defense:** Learner chat messages, definitions, and uploaded subtitle excerpts are delimited strictly inside `<untrusted_text>` blocks in Jinja prompts.
- **XSS & DOM boundary:** Only `core/api.js` calls `fetch()`; all dynamic text uses `textContent`, except `renderMarked()` which HTML-escapes first before converting only `**target**` spans. Placeholder SVGs escape text with `xml.sax.saxutils.escape`.
- **Upload & cache safety:** Uploads verify extension whitelist (`.srt`, `.txt`), byte ceiling (`MAX_UPLOAD_MB`), defensive decoding, and UUID storage names inside `data/uploads/`. Cached images use UUID filenames inside `data/cache/images/` and reject path traversal.
- **Credential secrecy:** `LLM_API_KEY` and `IMAGE_API_KEY` use `SecretStr`, are never returned by HTTP endpoints, and external HTTP failures sanitize errors cleanly.

## Verification & operations

```powershell
python scripts/migrate.py
python scripts/check_gate.py --phase FINAL
python scripts/smoke_test.py --phase FINAL
python scripts/backup_db.py
.\.venv\Scripts\python.exe -m pytest -q
```

- `check_gate.py --phase FINAL` verifies root layout, AST size (`<= 320` lines/module, `<= 55` lines/function), dependency layering, `fsrs` isolation in `scheduler.py`, frontend boundaries, Ruff lint + format, and the full `pytest` suite.
- `smoke_test.py --phase FINAL` launches an isolated Uvicorn subprocess against a fresh migrated/seeded temp database and verifies every HTML page, static asset, vendored Cytoscape bundle, OpenAPI surface, FTS search/lookup, FSRS scheduling, chat + background fault analysis, stories, calibration, media import/summarize, characters CRUD, image caching, vector Word Map, and phonetics drills before tearing down the child cleanly.

## Docker

```powershell
docker compose config
docker compose up --build
```

The container runs as a non-root user publishing exclusively on host loopback `127.0.0.1:8000`. Note: Docker runtime execution was unverified on the build Windows host because its Linux daemon was unavailable (`docker compose config` syntax passed in P0).

## Documentation & license

See [API](docs/API.md), [Architecture](docs/ARCHITECTURE.md), [Data model](docs/DATA_MODEL.md), [Manual QA](docs/MANUAL_QA.md), [Decisions](docs/DECISIONS.md), [Progress](docs/PROGRESS.md), [FINAL report](docs/reports/FINAL.md), `LICENSE` (MIT), and `THIRD_PARTY_NOTICES.md`.
