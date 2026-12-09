# Lexidia

**A local-first English learning workspace: real dictionary context, FSRS spaced repetition, AI conversation practice, and adaptive drills — all in one self-hosted app.**

<p align="center">
  <a href="https://github.com/philopateerreda/lexidia/actions/workflows/ci.yml"><img src="https://github.com/philopateerreda/lexidia/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/python-3.11%20%7C%203.12-3776AB?logo=python&logoColor=white" alt="Python 3.11 | 3.12">
  <img src="https://img.shields.io/badge/FastAPI-synchronous-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/SQLite-FTS5-003B55?logo=sqlite&logoColor=white" alt="SQLite FTS5">
  <img src="https://img.shields.io/badge/tests-144%20passing-brightgreen" alt="144 tests passing">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="MIT License">
</p>

## UI/UX Visualizations

<p align="center"><em>Concept visualizations exploring light parchment, forest emerald dark, and midnight navy &amp; gold directions for Lexidia's unified workspace (AI tutor chat, inline word lookup, priority word bank, semantic word network, and media context). Live offline app screenshots appear below.</em></p>

<p align="center">
  <img src="docs/visualizations/concept-light-parchment.jpg" alt="Lexidia UI/UX concept visualization in light parchment and cobalt blue showing Lexi AI tutor chat, inline definition popover, priority word bank, and word network" width="100%">
</p>

| Forest Emerald (Dark) | Midnight Navy &amp; Gold (Dark) |
|---|---|
| <img src="docs/visualizations/concept-dark-forest.jpg" alt="Lexidia UI/UX concept visualization in forest emerald and amber dark theme including Kimit and Coptic Roots module"> | <img src="docs/visualizations/concept-dark-midnight.jpg" alt="Lexidia UI/UX concept visualization in midnight navy and gold dark theme"> |

Lexidia is built for one learner running everything on their own machine. It ships with a **2,000-word offline starter dictionary** (WordNet definitions, CMUdict pronunciation, wordfreq frequency bands), uses the official **FSRS** library for scheduling, and works without any API key through a deterministic **mock LLM**. Point it at any OpenAI-compatible provider when you want real conversations.

> **Status:** all build phases (P0 through FINAL) are complete. The FINAL quality gate passes with **144 tests**, 0 architecture violations, and clean Ruff lint/format results.

<p align="center">
  <img src="docs/screenshots/dictionary.png" alt="Lexidia dictionary with ranked FTS5 search results" width="100%">
</p>

---

## Why Lexidia

- **Your vocabulary is the spine.** Every workflow — reviews, chat, stories, imports, fault drills, the graph — reads from and writes to the same `user_words` deck.
- **Learning in context.** Words are captured with the sentence where you met them; clozed reviews and provenance tabs bring that context back.
- **Real scheduling, not a toy.** Reviews use `fsrs==6.3.4` with Again/Hard/Good/Easy interval previews, UTC daily new-card limits, and cooldown-gated implicit credit when you naturally use a target word in chat.
- **Offline by default.** Dictionary, NLP, scheduling, calibration, phonetics, and the UI all work with no network. Only an external LLM or image provider needs internet.
- **One synchronous, inspectable stack.** No async ORM, no frontend build step, no hidden magic: FastAPI + SQLAlchemy 2.0 + SQLite + Jinja2 + vanilla ES modules.

## Features

| Page | What it does |
|---|---|
| **Dictionary** `/dictionary` | Ranked FTS5 prefix search, spaCy lemma and multi-word phrase lookup, IPA, approximate CEFR labels, collocations, and one-click saving to your deck. |
| **Word modal** (global) | Five keyboard-accessible tabs: **Definition** (with synonym contrast and a generated picture cue), **Context** (provenance sentence), **Watch** (YouGlish when enabled), **Image** (editable prompt, UUID-cached SVG/PNG), and **Related** (compact Cytoscape graph). |
| **Review** `/review` | Cloze cards from context sentences. `Space` reveals; keys `1`–`4` rate Again/Hard/Good/Easy with live FSRS interval previews. |
| **Words** `/words` | Searchable, filterable vocabulary table with learning/known/ignored status, target pinning, mastery bars, due dates, sources, ignore/remove, and pagination. |
| **Calibration** `/calibration` | Interactive A2–C2 passages with clickable tokens, live word capture, and an honest approximate CEFR estimate. |
| **Chat** `/chat` | Persistent sessions, built-in and custom personas, pinned target words, mastery credit for genuine usage, word suggestions, media-grounded mode, and browser text-to-speech. |
| **Stories** `/stories` | Stories woven around due/low-mastery or hand-picked words, with spaCy validation, found/missing reporting, and one automatic correction retry. |
| **Import** `/media` | `.srt` / `.txt` upload with cue cleaning and Krashen *i+1* Zipf/CEFR ranking; import the top candidates and generate condensed summaries. |
| **Characters** `/characters` | Three built-in AI personas plus custom character CRUD, with browser voice previews. |
| **Fault analytics** `/faults` | Silent background analysis of chat errors across 11 fixed categories, mastery penalties for related words, clean-streak milestones, and fix-sentence / choose-correct drills. |
| **Word map** `/wordmap` | Interactive graph combining WordNet relations, chat/context co-occurrence, and cosine-similarity neighbors from normalized `float32` spaCy vectors (`matrix @ vec`, cached in memory and on disk). |
| **Phonetics** `/phonetics` | General American IPA chart, IPA vs. simple-symbol toggle, CMUdict breakdowns, minimal-pair and symbol-match drills, and Web Speech playback. |

## Screenshots

<p align="center"><em>Demo data, dark theme, and the deterministic mock provider — exactly as the app runs offline.</em></p>

| Review with FSRS | Chat with persona & targets |
|---|---|
| <img src="docs/screenshots/review.png" alt="Review page showing a cloze card and reveal button"> | <img src="docs/screenshots/chat.png" alt="Chat page with saved sessions, persona selector, and target suggestions"> |
| **Word map** | **Story generator** |
| <img src="docs/screenshots/wordmap.png" alt="Word map graph for resilient with synonyms, hierarchy, and vector neighbors"> | <img src="docs/screenshots/stories.png" alt="Story generator with deck picker"> |
| **Fault analytics & drills** | **Phonetics** |
| <img src="docs/screenshots/faults.png" alt="Fault analytics dashboard with categories and drill player"> | <img src="docs/screenshots/phonetics.png" alt="Phonetics page with IPA chart and minimal pair drills"> |

## Tech stack

| Layer | Choice |
|---|---|
| Backend | Python 3.11–3.12, FastAPI (synchronous handlers), Uvicorn, Pydantic v2 |
| Data | SQLite with WAL + FTS5, SQLAlchemy 2.0 (sync), Alembic batch migrations, `BEGIN IMMEDIATE` write transactions with retries |
| NLP | spaCy `en_core_web_md` (process singleton), NLTK WordNet, CMUdict, wordfreq |
| Scheduling | Official [`fsrs`](https://pypi.org/project/fsrs/) 6.3.4, imported only by the scheduler module |
| LLM | Synchronous OpenAI-compatible client + deterministic offline mock, Pydantic-validated JSON with one repair retry |
| Frontend | Jinja2, BEM CSS with design tokens, vanilla JavaScript ES modules, vendored Cytoscape.js 3.30.2 |
| Quality | pytest, Ruff, custom AST/layering gate, phase-aware smoke tests |

## Architecture

```mermaid
flowchart LR
    B["Browser<br/>Jinja2 pages + ES modules"] --> R["web/ + api/routes<br/>validation + one service call"]
    R --> S["services/<br/>dictionary · vocab · flashcards · chat<br/>stories · media · faults · wordmap · phonetics"]
    S --> M[("SQLAlchemy models<br/>SQLite + FTS5")]
    S --> N["NLP<br/>spaCy · WordNet · CMUdict · wordfreq"]
    S --> L["LLM providers<br/>mock or OpenAI-compatible"]
    S --> F["FSRS scheduler"]
```

<details>
<summary><strong>Project structure</strong></summary>

```text
backend/app/
  api/routes/     HTTP endpoints (Pydantic input, one service call)
  core/           settings, database, transactions, UTC datetime, logging
  llm/            provider interface, OpenAI-compatible client, mock provider, prompts
  models/         SQLAlchemy ORM
  nlp/            spaCy engine, lemmatization, pronunciation, vectors
  schemas/        Pydantic request/response models
  services/       domain logic (dictionary, vocab, flashcards, chat, stories,
                  media, characters, faults, wordmap, phonetics, images)
  web/            Jinja page routes
frontend/
  templates/      layouts + page templates
  static/css/     tokens, base, components, pages
  static/js/      core (api, dom, shell), components, page controllers
  static/vendor/  pinned Cytoscape.js
data/seeds/       committed calibration, character, and phonetics data
data/raw|cache|db|uploads|backups   local runtime data (git-ignored)
scripts/          setup, dictionary builders, importers, gate, smoke test, backup
tests/            unit + integration suites
```

</details>

## Quick start

Requirements: **Python 3.11 or 3.12** and Git. No Node.js, database server, or API key is required.

```powershell
git clone https://github.com/philopateerreda/lexidia.git
cd lexidia

py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt

python scripts/setup_nlp_data.py          # spaCy medium model + NLTK WordNet
python scripts/build_starter_dictionary.py  # 2,000 offline dictionary entries
python scripts/seed_dev_data.py           # optional labeled [Demo] data
python scripts/run_dev.py
```

Open **http://127.0.0.1:8000**. API docs live at **http://127.0.0.1:8000/docs**.

On macOS/Linux, create the environment with `python3.11 -m venv .venv && source .venv/bin/activate`; the Python scripts are cross-platform.

- `setup_nlp_data.py` installs/verifies the spaCy model, downloads WordNet into `data/cache/nltk_data/`, and checks CMUdict and wordfreq.
- `build_starter_dictionary.py` generates real WordNet definitions with IPA, Zipf scores, and approximate CEFR bands when `data/raw/` is empty; it also ingests supported raw datasets when present.
- `seed_dev_data.py` is idempotent and adds clearly labeled demo cards, a sample conversation, a public-domain text excerpt, fault logs, and one milestone.

## Using a real LLM

The default configuration is **offline and deterministic** — the mock provider returns valid task-specific output so the whole app is testable without credentials or a network.

To get genuine conversation and generation, create `.env` (copy `.env.example`) and point it at any OpenAI-compatible endpoint. The API key stays in `.env`; it is never logged or returned by an endpoint.

```env
LLM_PROVIDER=openai_compatible
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=<your-key>
LLM_MODEL=<chat-model-id>
# Optional tiers — default to LLM_MODEL when omitted
LLM_FAST_MODEL=<fast-model-id>
LLM_SMART_MODEL=<stronger-model-id>
```

Local Ollama works the same way:

```env
LLM_PROVIDER=openai_compatible
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_MODEL=llama3.1
```

Restart the server after editing `.env`. Fast-tier tasks are chat replies, suggestions, fault judging, and drill choices; smart-tier tasks are stories, media summaries, fault analysis, synonym contrasts, and picture scenes.

## Configuration

All settings come from `backend/app/core/config.py` and are documented in `.env.example`. Defaults are safe for local use.

<details>
<summary><strong>Environment variables</strong></summary>

| Variable | Default | Purpose |
|---|---|---|
| `ENV` | `dev` | `dev` enables `/dev/styleguide`; `test`/`prod` disable it. |
| `HOST` / `PORT` | `127.0.0.1` / `8000` | Bind address; keep loopback-only. |
| `DATABASE_URL` | project `data/db/lexidia.db` | Synchronous SQLAlchemy SQLite URL. |
| `DATA_DIR` | project `data/` | Root for DB, caches, uploads, and vectors. |
| `LLM_PROVIDER` | `mock` | `mock` or `openai_compatible`. |
| `LLM_BASE_URL` | `http://127.0.0.1:11434/v1` | OpenAI-compatible API base. |
| `LLM_API_KEY` | *(empty)* | Optional bearer secret (`SecretStr`). |
| `LLM_MODEL` | `mock` | Default model identifier. |
| `LLM_FAST_MODEL` | falls back to `LLM_MODEL` | Fast tier for chat and small judgments. |
| `LLM_SMART_MODEL` | falls back to `LLM_MODEL` | Smart tier for stories and summaries. |
| `LLM_TIMEOUT_SECONDS` / `LLM_MAX_TOKENS` | `60` / `512` | Request timeout and completion cap. |
| `IMAGE_PROVIDER` | `placeholder` | Offline SVG cue, or `openai_compat` image generation. |
| `IMAGE_BASE_URL` / `IMAGE_API_KEY` / `IMAGE_MODEL` | *(empty)* | Optional remote image backend. |
| `SPACY_MODEL` | `en_core_web_md` | English pipeline with medium word vectors. |
| `NLP_LAZY_LOAD` | `false` | Defer spaCy loading until first use. |
| `MAX_UPLOAD_MB` | `5` | Upload ceiling for `.srt` / `.txt`. |
| `YOUGLISH_ENABLED` | `true` | Enable the Watch tab widget; the external link always works. |
| `DAILY_NEW_CARD_LIMIT` | `20` | New cards allowed per UTC day. |
| `CHAT_HISTORY_MESSAGES` | `20` | Recent messages sent to the LLM. |
| `TARGET_WORD_LIMIT` | `20` | Maximum pinned chat targets. |
| `MASTERY_GAIN` | `0.25` | Mastery gained when a learning word is used naturally. |
| `IMPLICIT_REVIEW_COOLDOWN_HOURS` | `12` | Minimum gap between implicit `Good` reviews from chat. |
| `MEDIA_SUMMARY_WORD_BUDGET` | `1200` | Transcript word budget for smart-tier summaries. |

</details>

## Verification

```powershell
python scripts/check_gate.py --phase FINAL
python scripts/smoke_test.py --phase FINAL
python -m pytest -q
```

- The **quality gate** enforces the root layout, module size (≤ 320 lines) and function size (≤ 55 lines), dependency direction, `fsrs` import isolation, frontend boundaries, Ruff lint/format, and the full test suite. Latest run: **144 passed, 0 static violations, 197 files formatted**.
- The **smoke test** launches an isolated Uvicorn subprocess against a fresh migrated/seeded database and exercises every page, FTS search, FSRS scheduling, chat with background fault analysis, stories, calibration, media import, characters, image caching, the vector word map, and phonetics before tearing the server down.
- Unit and integration tests are offline and deterministic; they use the mock provider and never require external datasets.

## Optional datasets

External datasets are never bundled. Drop supported files into `data/raw/` and run the matching importer — reruns are idempotent and rebuild FTS5 safely.

```powershell
# Oxford vocabulary CSV (definitions, IPA, collocations)
python scripts/import_dictionary.py data/raw/oxford_vocabulary.csv --format oxford
python scripts/enrich_ipa.py data/raw/oxford_vocabulary.csv

# 10,000 CEFR-labelled words
python scripts/enrich_cefr.py data/raw/cefr_words.csv

# Kaikki / Wiktionary JSONL or JSONL.GZ (streamed, Zipf-filtered)
python scripts/import_dictionary.py data/raw/raw-wiktextract-data.jsonl.gz --format kaikki --minimum-zipf 2.0
```

Supported CEFR-labelled reading CSVs can also extend calibration passages; see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Missing datasets never block tests or starter-dictionary generation.

## Docker

```powershell
docker compose config
docker compose up --build
```

The container runs as a non-root user and publishes only on host loopback `127.0.0.1:8000`. Docker Compose syntax was verified during development, but the container build/runtime was **not executed** on the Windows build host because its Linux daemon was unavailable.

## Security & privacy

- **Single-user, local-only:** there is no authentication by design. Bind to `127.0.0.1` and never expose Lexidia to untrusted networks.
- **Prompt-injection boundary:** chat text, definitions, and subtitles are wrapped in explicit `<untrusted_text>` delimiters inside Jinja prompts with `StrictUndefined`.
- **XSS boundary:** only `core/api.js` calls `fetch()`; dynamic content uses `textContent`. The single HTML helper, `renderMarked()`, escapes everything before converting only `**word**` spans.
- **Uploads & caches:** extension whitelist, size cap, defensive UTF-8/Latin-1 decoding, UUID filenames, and path-traversal checks.
- **Secrets:** API keys use `SecretStr`, are read only from `.env`, and are never logged or returned in responses.

## Documentation

- [Architecture](docs/ARCHITECTURE.md) · [API reference](docs/API.md) · [Data model](docs/DATA_MODEL.md)
- [Manual QA matrix](docs/MANUAL_QA.md) · [Decision log](docs/DECISIONS.md) · [Progress](docs/PROGRESS.md)
- [FINAL verification report](docs/reports/FINAL.md) · [Build specification](docs/BUILD_SPEC.md)

## License

MIT — see [LICENSE](LICENSE). Third-party attributions and dataset notes are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
