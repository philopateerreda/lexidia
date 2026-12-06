# AUTONOMOUS END-TO-END EXECUTION DIRECTIVE: LEXIDIA (BUILD SPEC v3)

You are building **Lexidia** (from Greek λέξις "word" + παιδεία "education"), an open-source English-learning web app up to Roadmap Level 4, inside `D:\progs\IDE\MainProjs\NLP\lexidia`.

## UNATTENDED AUTONOMOUS RUN RULES (CRITICAL — READ FIRST)
The user is away and will NOT respond until the entire project is finished.
1. **DO NOT STOP BETWEEN PHASES.** Execute ALL phases in strict sequence from start to finish without pausing for human approval:
   `P0 → P1a → P1b → P2a → P2b → P3a → P3b → P3c → P4a → P4b → P4c → FINAL`
2. **DO NOT ASK QUESTIONS.** Make pragmatic engineering decisions for any unspecified detail and log them in `docs/DECISIONS.md`.
3. **NEVER HANG THE TERMINAL.**
   - Never run long-lived servers (`uvicorn`) in the foreground. All live smoke tests MUST run through `scripts/smoke_test.py`, which launches Uvicorn in a subprocess on a free port, polls `/api/health` with a timeout, verifies endpoints/pages, and kills the subprocess inside a `finally:` block.
   - Always pass non-interactive flags (`git commit -m "..."`, `pip install --no-input`, etc.).
4. **PERSIST YOUR MEMORY FIRST (COMPACTION-PROOFING).** As your very first file writes in P0, save:
   - `AGENTS.md` (core rules & frozen architecture)
   - `.qoder/rules/backend.md` (backend/NLP/DB/LLM rules)
   - `.qoder/rules/frontend.md` (design system/XSS/vanilla JS rules)
   - `docs/BUILD_SPEC.md` (this full specification)
   Before starting EVERY phase, re-read `docs/PROGRESS.md` and the next phase section in `docs/BUILD_SPEC.md`. After each phase passes its automated gate, append to `docs/PROGRESS.md`, commit, and **immediately begin the next phase**.
5. **MISSING EXTERNAL DATASETS MUST NOT BLOCK YOU.** If `data/raw/` does not yet contain Kaggle/Kaikki files, do NOT stop. Build and thoroughly test all pluggable importers (`oxford_cefr_csv`, `kaikki_jsonl`, `generic_csv`, `cefr_enrichment_csv`) using fixture files, AND create `scripts/build_starter_dictionary.py` to populate SQLite with ~2,000 real high-frequency English lemmas from local NLTK WordNet + `cmudict` + `wordfreq` (never invented definitions) so the entire app works end-to-end immediately.
6. **EXTERNAL TOOL FALLBACKS.** If Docker is unavailable or daemon is stopped, write a valid `Dockerfile` and `docker-compose.yml`, log "Docker unavailable on host during run" honestly in `docs/reports/`, and continue. If offline and Cytoscape.js cannot be downloaded in P4b, document cleanly in `docs/reports/P4b.md` under Unverified/Limitations and keep moving.
7. **SELF-HEALING GATE LOOP.** At the end of EVERY phase, run `python scripts/check_gate.py --phase <ID>` and `python scripts/smoke_test.py --phase <ID>`. If any check fails, diagnose and fix it honestly (up to 5 attempts per failure). Never delete, skip, weaken, or fake tests to pass. Only move to the next phase when the gate exits `0`.

---

## PART 0: CORE ENGINEERING RULES

1. **One phase at a time, in order.** Finish each phase completely, pass `scripts/check_gate.py`, save `docs/reports/<ID>.md`, update docs, commit, then proceed immediately to the next phase.
2. **Never guess an API.** Before using any third-party library, inspect its installed version (`pip show <pkg>`) and real Python signature/source in `.venv`. Pay special attention to `fsrs` (**PyPI package is `fsrs`, NOT `py-fsrs`**), `spacy`, `wordfreq`, `pysrt`, `nltk` (WordNet), `cmudict`, `sqlalchemy` (2.0), `alembic`, `pydantic-settings`, `numpy`, and `Cytoscape.js`.
3. **Never fabricate.** Paste real command outputs into phase reports. Never claim a command or feature ran if it did not.
4. **Never cheat tests.** Do not delete, skip, weaken, or special-case tests, and do not mock the unit under test.
5. **Frozen decisions.** Stack (A2), folder tree (A3), layering (A4), and `user_words` spine (A5) are frozen.
6. **Legacy folder is strictly read-only.** `D:\progs\IDE\MainProjs\NLP\textAnalytics` may ONLY be read/copied from, NEVER modified. If unreadable, document in `docs/LEGACY_AUDIT.md` and implement the clean `backend/app/nlp/` core per P0 directly without stopping.
7. **Windows PowerShell compatibility.** Use `pathlib.Path` everywhere. Write all helper scripts in Python (`scripts/*.py`), never `.bat` or `.sh`.
8. **Vertical slices + Conventional Commits.** For each feature: model/migration → service → unit test → route → integration test → UI → docs → commit (`feat:`, `fix:`, `refactor:`, `test:`, `docs:`, `chore:`).
9. **Size & cleanliness limits.** Keep modules under ~300 lines and functions under ~50 lines. Full type hints on every signature; docstrings on every public class and function.
10. **Stay in scope.** Do not build, stub, or scaffold anything in the Out of Scope list (A1). Log ideas in `docs/DECISIONS.md` under "Proposed, not built".

---

## PART A: FROZEN REFERENCE

### A1. Product and Scope
Core loop: the user chats with an AI, double-clicks words (or highlights 1–3 word phrases/phrasal verbs) they don't know, saves them as FSRS flashcards, and the app tracks whether they later use those words correctly in chat.

**In scope (Levels 1–4):**
- **Level 1:** Monolingual dictionary (with CEFR/IPA/collocations + FTS5 search), double-click & phrase-selection capture, FSRS flashcards, simple LLM chat, "story from N deck words".
- **Level 2:** Vocabulary calibration chat (CEFR-backed + Zipf fallback), target words with mastery weights (with meta-question guard), suggestion card above chat input, synonym-contrast & mental-scene actions, auto-play browser TTS.
- **Level 3:** SRT/TXT film/episode importer (with Krashen *i+1* CEFR-aware scoring), YouGlish embed in word modal, editable cached AI dictionary images, custom chat characters.
- **Level 4:** Silent background fault logging + drill page + "learned by mimicking" milestone, fast vector-backed interactive word-relationship graph, phonetics page (IPA + simple symbols + two drills).

**Out of scope (DO NOT build, stub, or scaffold):**
- Real-time voice chat, speech-to-text, pronunciation scoring, IELTS or four-skills grading.
- Leagues, teams, XP, leaderboards, community features.
- Chrome extension, OS-wide floating shortcut, desktop or mobile apps.
- User registration/login (single default local user `id=1`).
- Training any custom neural network.

### A2. Tech Stack (Frozen)
- **Language:** Python 3.12 (3.11 acceptable; NOT 3.9).
- **Web:** FastAPI + Jinja2 templates, served by Uvicorn.
- **Database:** SQLite with `WAL`, `foreign_keys=ON`, `synchronous=NORMAL`, `busy_timeout=30000`, `check_same_thread=False`, via SQLAlchemy 2.0 typed ORM (`Mapped[...]`).
- **Migrations:** Alembic with `render_as_batch=True`.
- **Settings & Validation:** Pydantic v2 + `pydantic-settings` (`.env`).
- **NLP:** `spacy` with `en_core_web_md` (vectors used in P4b), `wordfreq`, `numpy` (for fast vectorized cosine similarity in P4b).
- **Subtitles:** `pysrt` (+ tested regex fallback).
- **Lexical Relations:** WordNet via `nltk.corpus.wordnet` ONLY (do NOT reuse legacy NLTK script).
- **Pronunciation:** `cmudict`.
- **Spaced Repetition:** `fsrs` (PyPI package `fsrs`; NO hand-written SRS math).
- **LLM:** Internal `LLMProvider` interface: synchronous OpenAI-compatible HTTP provider (`httpx.Client`) + deterministic `MockLLMProvider`. Supports `LLM_MODEL` plus optional `LLM_FAST_MODEL` and `LLM_SMART_MODEL` (defaulting to `LLM_MODEL`).
- **Text-to-Speech:** Browser Web Speech API (`speechSynthesis`) only.
- **Frontend:** Plain HTML (Jinja2), CSS (BEM + tokens), vanilla JS ES modules (`<script type="module">`). NO React, Vue, Svelte, jQuery, Tailwind, Bootstrap, npm, or bundler.
- **Graph:** Cytoscape.js (single vendored file in `frontend/static/vendor/`).
- **Tests / Lint:** `pytest` + FastAPI `TestClient`; `ruff` (check + format) configured in `pyproject.toml`.
- **Containers / CI:** One `Dockerfile` (`python:3.12-slim`), one `docker-compose.yml`, `.github/workflows/ci.yml` running `ruff`, `pytest`, and `scripts/check_gate.py`.
- **Concurrency style:** Synchronous `def` route handlers, synchronous `httpx.Client`, `FastAPI BackgroundTasks` opening its own DB session with a `BEGIN IMMEDIATE` write-retry helper. Do NOT mix `async def` routes or async SQLAlchemy.

### A3. Repository Layout (Frozen: 6 Top-Level Folders)
Create the 6 folders in P0. Create sub-packages only when needed (no empty placeholders). Every Python package gets an `__init__.py` with a one-line docstring.

```text
lexidia/
├── backend/
│   ├── alembic.ini
│   ├── migrations/
│   └── app/
│       ├── main.py                  # app factory, routers, lifespan
│       ├── core/                    # config, database, logging, errors, deps, constants
│       ├── models/                  # SQLAlchemy 2.0 models, one module per aggregate
│       ├── schemas/                 # Pydantic request/response models
│       ├── api/routes/              # JSON endpoints, one module per domain
│       ├── web/                     # HTML page routes (thin)
│       ├── services/                # ALL business logic, one subpackage per domain
│       │   ├── dictionary/  flashcards/  chat/  vocab/  media/
│       │   └── characters/  images/  faults/  wordmap/  phonetics/
│       ├── nlp/                     # spaCy engine, analyzer, cleaning, subtitles, frequency
│       └── llm/
│           ├── providers/           # base.py, openai_compat.py, mock.py
│           └── prompts/             # Jinja2 templates (*.j2), one per task
├── frontend/
│   ├── templates/                   # layouts/, pages/, partials/
│   └── static/
│       ├── css/                     # base/ (tokens, reset, typography), components/, pages/
│       ├── js/                      # core/, components/, pages/
│       ├── vendor/                  # Cytoscape single file
│       └── img/
├── data/
│   ├── raw/        # user-downloaded Kaggle/Kaikki datasets (git-ignored)
│   ├── seeds/      # small committed JSON seeds
│   ├── cache/      # generated images + word_vectors.npz (git-ignored)
│   ├── db/         # SQLite file (git-ignored)
│   ├── uploads/    # uploaded SRT/TXT (git-ignored)
│   └── backups/    # DB backups (git-ignored)
├── scripts/        # Python CLI helpers (including check_gate.py, smoke_test.py)
├── tests/          # unit/ (mirrors backend/app), integration/, fixtures/
└── docs/           # BUILD_SPEC, PROGRESS, ARCHITECTURE, DATA_MODEL, API, DECISIONS, LEGACY_AUDIT, MANUAL_QA, reports/
```

**Allowed hidden root folders:** `.git/`, `.github/`, `.qoder/`.
**Allowed root files ONLY:** `AGENTS.md`, `README.md`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, `pyproject.toml`, `requirements.txt`, `requirements-dev.txt`, `.env.example`, `.gitignore`, `.editorconfig`, `.dockerignore`, `.pre-commit-config.yaml`, `Dockerfile`, `docker-compose.yml`.

### A4. Architecture Rules (Enforced by `scripts/check_gate.py`)
`web/ & api/routes/  →  services/  →  models/, nlp/, llm/`
- Route handlers: Pydantic validation, call one service function, return schema/template. Zero business logic, zero SQL, zero `sqlalchemy` imports.
- Services: Take `Session` and collaborators (`LLMProvider`, etc.) as explicit parameters. Never import `fastapi`, `api/`, or `web/`.
- `nlp/` and `llm/`: Zero imports from `models/` or `core/database.py`.
- Config: Only via `core/config.py` (`Settings`). Tunable numbers live in `core/constants.py` or `Settings` with comments. Zero scattered `os.getenv` or hard-coded URLs/paths/models/keys.
- spaCy singleton: Loads once per process in `nlp/engine.py`, preloaded in lifespan unless `NLP_LAZY_LOAD=true`.
- BackgroundTasks: Must open a fresh DB session and write through `write_transaction()` (`BEGIN IMMEDIATE` with 3 jittered retries on SQLite `OperationalError`). Never reuse request session.
- Datetimes: Timezone-aware UTC everywhere via a single `UTCDateTime` SQLAlchemy `TypeDecorator` in `core/database.py` (stores naive UTC, returns aware UTC).
- Structured LLM output: Always requested as JSON, validated with Pydantic, retried once with a repair prompt on failure, then falls back cleanly or raises `ExternalServiceError`.
- Errors: Small hierarchy in `core/errors.py` (`NotFoundError`, `ValidationFailed`, `ConflictError`, `ExternalServiceError`) mapped to `{"error": {"code": "...", "message": "..."}}`.
- Logging: Standard `logging` configured once in `core/logging.py`. Zero `print()` inside `backend/app/`.

### A5. Data Model (Frozen Spine)
SQLAlchemy 2.0 typed models, migrated via Alembic (one migration per phase that changes schema). Keep `docs/DATA_MODEL.md` updated.
- **`users`**: `id` (default local user `id=1` created at startup if missing), `username`, `cefr_estimate` (added P2a), `calibrated_at` (added P2a), `created_at`. Dependency `get_current_user` returns user 1.
- **`dictionary_entries`** (shared, read-mostly): `id`, `headword`, `headword_lower` (indexed), `pos` (nullable), `definition`, `ipa` (nullable), `cefr_level` (nullable: `A1`–`C2`), `zipf_score` (nullable float), `example_sentence` (nullable text), `collocations` (nullable JSON list), `source`, `created_at`. Deduplicated on `(headword_lower, definition)`. Paired with SQLite FTS5 virtual table `dictionary_fts` for instant search.
- **`user_words`** (the spine): `id`, `user_id`, `lemma` (lowercase; supports single lemmas and 2–3 word phrases), `dictionary_entry_id` (nullable FK), `pos` (nullable), `status` (`learning | known | ignored`), `source` (`chat | story | calibration | srt | manual`), `source_ref_id` (nullable), `context_sentence` (nullable), `is_target` (bool, default False), `mastery_weight` (float 0..1, default 0.0), `last_used_at` (nullable UTC), `fsrs_card` (text JSON serialized via `fsrs`'s own serialization; nullable when not `learning`), `due` (indexed UTC, denormalized), `state` (int, nullable), `last_review` (nullable UTC), `chosen_image_id` (added P3c), `created_at`. Unique on `(user_id, lemma)`. Only `learning` words appear in review queue.
- **`review_logs`**: `id`, `user_word_id`, `rating`, `reviewed_at`, `due_after`, `kind` (`manual | implicit_chat`).
- **`chat_sessions`**: `id`, `user_id`, `title`, `mode` (`free | calibration | story | media`), `created_at`; `character_id` and `media_source_id` added in P3b.
- **`chat_messages`**: `id`, `session_id`, `role`, `content`, `meta` (JSON), `created_at`.
- Later tables created ONLY in the phase that introduces them: `media_sources`, `media_words`, `characters`, `word_images`, `error_logs`, `error_category_stats`, `milestones`.

### A6. LLM Layer
- `llm/providers/base.py`: abstract `LLMProvider.chat(messages, *, model=None, temperature=0.7, max_tokens=512, json_mode=False) -> str`.
- `openai_compat.py`: OpenAI-compatible `/chat/completions` via sync `httpx.Client`. Reads `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_FAST_MODEL`, `LLM_SMART_MODEL`, `LLM_TIMEOUT_SECONDS`, `LLM_MAX_TOKENS`. Maps timeouts/non-200/malformed JSON to `ExternalServiceError`. Never logs or exposes API key.
- `mock.py`: Deterministic offline provider selecting canned outputs by task hint; returns schema-valid JSON for JSON tasks. Full test suite MUST pass with `LLM_PROVIDER=mock` and zero network.
- `llm/prompts/*.j2`: Rendered via `PromptRenderer` using Jinja2 `StrictUndefined`. Every template starts with a comment header (purpose, inputs, expected output). Unit test renders every `.j2` template with sample inputs.
- `LLMService`: Exposes `complete_text(task, tier="fast", **vars)` and `complete_json(task, schema, tier="smart", **vars)` (with 1 repair retry). Caps chat history at `CHAT_HISTORY_MESSAGES`; never calls LLM inside a loop over many items.

### A7. Legacy Project Reuse (`D:\progs\IDE\MainProjs\NLP\textAnalytics`)
- Read-only audit: inspect every file in the legacy repo and document it in `docs/LEGACY_AUDIT.md` (file, role, fate: reused/refactored/dropped + why).
- Refactor ONLY the spaCy sub-project's NLP core (lemmatization, POS, NER, OOP structure, vocab-candidate filtering) and DB backup feature into `backend/app/nlp/` and `scripts/backup_db.py`.
- Drop the NLTK script, `.bat`, `config.ini`, standalone SQLite vocab schema, and Python 3.9 base.
- If a usable legacy SQLite vocab table exists, add optional `scripts/import_legacy_vocab.py` importing rows as `status=learning, source=manual`; otherwise note in `LEGACY_AUDIT.md`.

### A8. Security, Privacy & Safety
- Uploads: `.srt` and `.txt` only; enforce `MAX_UPLOAD_MB`; save under UUID filenames in `data/uploads/` (never client filename in filesystem path); decode UTF-8 / UTF-8-SIG / Latin-1 defensively.
- Prompt injection defense: Wrap untrusted text (user messages, subtitles, imported text) in delimited blocks (`<untrusted_text>...</untrusted_text>`) instructing the model to treat it strictly as data.
- XSS: All user/LLM text via `textContent`. Only `**word**` emphasis allowed via one `renderMarked()` helper that HTML-escapes first before converting markers to `<strong>`. No other `innerHTML`, no `onclick=`, no inline styles.
- Network: Bind `127.0.0.1` by default (`HOST` setting + `docker-compose.yml`). State in README not to expose publicly.
- Licenses: MIT `LICENSE` unless changed; `THIRD_PARTY_NOTICES.md` populated from installed package metadata + dataset source attribution.

### A9. Frontend Design System (Frozen — Use Verbatim)
- Theme: `data-theme="light|dark"` on `<html>`. One tiny inline `<script>` in `<head>` (the ONLY allowed inline JS) restores theme from `localStorage` / `prefers-color-scheme` before first paint. Toggle in sidebar.
- Cache busting: Static CSS/JS `<link>`/`<script>` tags include `?v={{ app_version }}`.
- Create `frontend/static/css/base/tokens.css` with EXACTLY these tokens (extend only by adding tokens):

```css
:root {
  --color-bg: #f7f8fb;
  --color-surface: #ffffff;
  --color-surface-2: #f0f2f7;
  --color-border: #e3e6ee;
  --color-text: #1b1f2a;
  --color-text-muted: #5f6677;
  --color-accent: #4f46e5;
  --color-accent-hover: #4338ca;
  --color-accent-soft: #eceafd;
  --color-on-accent: #ffffff;
  --color-success: #138a5b;
  --color-warning: #b7791f;
  --color-danger: #c53030;
  --color-focus: #4f46e5;

  --font-sans: system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  --text-xs: 0.75rem;  --text-sm: 0.875rem; --text-md: 1rem;
  --text-lg: 1.125rem; --text-xl: 1.375rem; --text-2xl: 1.75rem;
  --leading: 1.55;

  --space-1: 4px;  --space-2: 8px;  --space-3: 12px; --space-4: 16px;
  --space-5: 24px; --space-6: 32px; --space-7: 48px;

  --radius-sm: 8px; --radius-md: 14px; --radius-pill: 999px;
  --shadow-1: 0 1px 2px rgb(16 24 40 / 6%);
  --shadow-2: 0 8px 24px rgb(16 24 40 / 10%);

  --sidebar-w: 248px;
  --content-max: 920px;
  --dur: 160ms;
  --ease: cubic-bezier(0.2, 0.7, 0.2, 1);
}

:root[data-theme="dark"] {
  --color-bg: #0f1220;
  --color-surface: #171a2b;
  --color-surface-2: #1e2238;
  --color-border: #2a2f4a;
  --color-text: #e8eaf3;
  --color-text-muted: #9aa1b8;
  --color-accent: #818cf8;
  --color-accent-hover: #a5b4fc;
  --color-accent-soft: #25274a;
  --color-on-accent: #0f1220;
  --color-success: #3ecf8e;
  --color-warning: #f5b942;
  --color-danger: #f87171;
  --color-focus: #a5b4fc;
  --shadow-1: 0 1px 2px rgb(0 0 0 / 40%);
  --shadow-2: 0 8px 24px rgb(0 0 0 / 45%);
}
```

- Zero raw colors/spacings/radii outside `tokens.css`; use `var(--...)` everywhere.
- Shell: 248px sidebar (collapses to top bar with menu button below 800px), centered max-920px column, demo-mode badge in header when `LLM_PROVIDER=mock`, sidebar due-count badge on Review. Only link pages built so far.
- Components (one CSS file each in `css/components/`): button, icon-button, input, card, chip, badge, modal (`<dialog>`), toast, tabs, spinner/skeleton, empty-state, chat-bubble, progress-bar.
- Accessibility: 150–200ms motion (disabled on `prefers-reduced-motion`), visible focus rings, `aria-label` on icon buttons, inline SVGs only (no emoji chrome), WCAG AA contrast, usable at 360px, keyboard review (`Space` reveal, `1`–`4` rate), loading/empty/error states on every view.
- Dev style guide: `/dev/styleguide` enabled only when `ENV=dev`.
- JS architecture: `core/api.js` is the ONLY file calling `fetch()`. `components/wordCapture.js` attaches to containers and handles BOTH `dblclick` (single word) AND 1–3 word `mouseup` selection (floating "Look up" chip for phrasal verbs/idioms), opening shared `components/wordModal.js`.

### A10–A12. Automated Quality Gate (`scripts/check_gate.py`)
Build `scripts/check_gate.py` in P0 and run it at the end of EVERY phase (exits non-zero on failure):
1. Runs `ruff check .`, `ruff format --check .`, and `pytest -q`.
2. Verifies repo root has ONLY the 6 allowed folders, allowed hidden folders (`.git`, `.github`, `.qoder`), and allowed root files.
3. AST-scans `backend/app/**/*.py`: fails on files > 320 lines, functions > 55 lines, `print(`, bare `except:`, `TODO`/`FIXME`, `NotImplementedError` (outside abstract base methods).
4. Enforces layering imports via AST:
   - `api/` and `web/` cannot import `sqlalchemy` or `app.models`.
   - `services/` cannot import `fastapi`, `app.api`, or `app.web`.
   - `nlp/` and `llm/` cannot import `app.models` or `app.core.database`.
   - `fsrs` imported ONLY inside `services/flashcards/scheduler.py`.
5. Scans `frontend/`: fails on `TODO`, `FIXME`, `onclick=`, `console.log`, and any `innerHTML` outside `renderMarked()` in `js/core/dom.js`.
6. After `check_gate.py` passes, run `python scripts/smoke_test.py --phase <ID>`, write `docs/reports/<ID>.md` (Summary, New/changed files, PowerShell run commands, Real verification output, Acceptance checklist, Decisions/deviations, Unverified/limitations, Commit list), update `docs/API.md`, `DATA_MODEL.md`, `MANUAL_QA.md`, `DECISIONS.md`, `PROGRESS.md`, commit, and **immediately proceed to the next phase**.

---

## PART B: PHASES (EXECUTE ALL IN ORDER WITHOUT STOPPING)

### P0: Foundation, Rules, Automated Gate & Legacy NLP Reuse
1. Environment check: verify Python (3.11/3.12), create `.venv`, check Docker availability, check `D:\progs\IDE\MainProjs\NLP\textAnalytics`.
2. Legacy audit: read every file of the legacy repo (read-only) and write `docs/LEGACY_AUDIT.md`.
3. Create the 6 folders, root files (`AGENTS.md`, `.qoder/rules/backend.md`, `.qoder/rules/frontend.md`, `docs/BUILD_SPEC.md`, `README.md`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, `pyproject.toml`, `requirements.txt`, `requirements-dev.txt`, `.env.example`, `.gitignore`, `.editorconfig`, `.dockerignore`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml`). Initialize git and make initial commit.
4. Install pinned dependencies into `.venv` (`fastapi`, `uvicorn`, `jinja2`, `python-multipart`, `sqlalchemy`, `alembic`, `pydantic`, `pydantic-settings`, `httpx`, `spacy`, `wordfreq`, `pysrt`, `nltk`, `cmudict`, `fsrs`, `numpy`; dev: `pytest`, `ruff`). Verify every installed version with `pip show`.
5. Core modules:
   - `core/config.py` (`Settings`: `ENV`, `HOST=127.0.0.1`, `PORT=8000`, `DATABASE_URL`, `DATA_DIR`, `LLM_PROVIDER=mock`, `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_FAST_MODEL`, `LLM_SMART_MODEL`, `LLM_TIMEOUT_SECONDS`, `LLM_MAX_TOKENS`, `IMAGE_PROVIDER=placeholder`, `IMAGE_BASE_URL`, `IMAGE_API_KEY`, `IMAGE_MODEL`, `SPACY_MODEL=en_core_web_md`, `NLP_LAZY_LOAD=false`, `MAX_UPLOAD_MB=5`, `YOUGLISH_ENABLED=true`).
   - `core/database.py`: SQLAlchemy 2.0 engine, SQLite pragmas (`WAL`, `foreign_keys=ON`, `synchronous=NORMAL`, `busy_timeout=30000`, `check_same_thread=False`), `UTCDateTime` TypeDecorator, `get_session`, `SessionLocal`, and `write_transaction(session)` helper (`BEGIN IMMEDIATE` with 3 jittered retries on SQLite lock errors).
   - `core/logging.py`, `core/errors.py` + exception handlers, `core/constants.py`, `core/deps.py` (`get_current_user`).
6. App & Alembic: `main.py` app factory with lifespan (create default user `id=1`, preload spaCy unless lazy), static/template mounts, `GET /api/health` returning `{status, version, llm_provider, spacy_model_loaded}`. Configure Alembic (`render_as_batch=True`), initial migration for `users`, `scripts/migrate.py`.
7. NLP core (`backend/app/nlp/`, refactored from legacy spaCy project):
   - `engine.py` (spaCy singleton; helpful error pointing to `python scripts/setup_nlp_data.py`).
   - `text_cleaning.py` (whitespace, quotes, HTML entities).
   - `frequency.py` (`wordfreq.zipf_frequency` wrapper).
   - `analyzer.py` (`TextAnalyzer.analyze(text) -> AnalysisResult` with sentences + `LemmaOccurrence(lemma, pos, surface_forms, count, context_sentence, zipf)`; excludes entities `PERSON/GPE/ORG/LOC/NORP/FAC`, proper nouns, stop words, punctuation, numbers, non-alpha, len < 3 — configurable constants; plus `lemmatize_word(word)` and `normalize_phrase(text)`).
8. Scripts: `scripts/setup_nlp_data.py` (downloads `en_core_web_md`, WordNet, verifies `cmudict`; idempotent — RUN IT in P0), `scripts/backup_db.py` (Python `sqlite3.backup`), `scripts/run_dev.py`, `scripts/check_gate.py` (full AST/layering/ruff/pytest checker from A10–A12), `scripts/smoke_test.py` (non-blocking subprocess server smoke tester), and optional `scripts/import_legacy_vocab.py` if legacy DB is usable.
9. Docker: `Dockerfile` (`python:3.12-slim`, non-root user, healthcheck) and `docker-compose.yml` (`127.0.0.1` port bind).
10. Tests + Docs + Gate (`check_gate.py --phase P0`, `smoke_test.py --phase P0`, report, commit) → immediately start P1a.

### P1a: Design System, Modern Dictionary, Deck & FSRS Review
**Backend:**
1. Models + Alembic migration: `dictionary_entries` (including `cefr_level`, `zipf_score`, `example_sentence`, `collocations`), SQLite FTS5 `dictionary_fts` virtual table, `user_words`, `review_logs`.
2. Pluggable dictionary importer (`services/dictionary/importer.py` + `scripts/import_dictionary.py` + `scripts/enrich_cefr.py` + `scripts/enrich_ipa.py`):
   - Supports 4 formats: (a) Kaggle `oxford-english-vocabulary-with-ipa-and-collocations` CSV, (b) Kaikki/Wiktionary `.jsonl` / `.jsonl.gz` (stream-filtered to English + Zipf threshold), (c) generic Kaggle English-dictionary CSV (`anthonytherrien` or OPTED), (d) Kaggle `10-000-english-words-cerf-labelled` CEFR enrichment CSV.
   - Auto-detects schema/columns, trims, deduplicates, computes `zipf_score` via `wordfreq`, chunks inserts, rebuilds `dictionary_fts`, fully idempotent.
   - Build & run `scripts/build_starter_dictionary.py`: populates ~2,000 real common English lemmas (from WordNet + `cmudict` IPA + `wordfreq` Zipf + approximate starter CEFR band) if `data/raw/` has no external files yet, plus imports any files actually present in `data/raw/`.
3. Dictionary API: `GET /api/dictionary/search?q=` (FTS5 + prefix ranked by `cefr_level`/`zipf_score`) and `GET /api/dictionary/lookup?word=` (supports single words lemmatized via NLP AND 2–3 word phrases; falls back to surface form; includes `in_deck`, `user_word_id`, `is_target`, `cefr_level`, `ipa`, `collocations`).
4. Flashcards: `services/flashcards/scheduler.py` (ONLY file importing `fsrs` — verify real installed `fsrs` API first: create card, rate, serialize/deserialize, preview next intervals) and `services/flashcards/deck.py` (`add_word`, `get_due_queue`, `review`, `stats`, daily new-card limit). Endpoints under `/api/words` and `/api/review`.

**Frontend:**
1. Full A9 design system (`tokens.css`, `reset.css`, `typography.css`, all component CSS files, shell/sidebar, theme toggle, toast manager, modal `<dialog>`, `/dev/styleguide`).
2. `core/api.js`, `core/dom.js` (with `renderMarked()`), `components/wordModal.js` (v1: headword, POS, CEFR badge, IPA, definitions, collocations, Add/In-deck button, double-click inside definitions), `components/wordCapture.js` (`dblclick` + 1–3 word `mouseup` selection popup).
3. Pages: Dictionary (live search + click modal), Review (A9 wireframe: cloze context, Space reveal, 1–4 rating buttons with interval previews, progress bar, empty state, sidebar due count), Words (searchable, paginated, status/due/source, ignore/remove).

Tests + Gate + Report + Commit → immediately start P1b.

### P1b: LLM Layer, Chat & Story Generator
**Backend:**
1. Implement A6 in full: `LLMProvider`, `OpenAICompatProvider` (supporting `LLM_FAST_MODEL`/`LLM_SMART_MODEL`), `MockLLMProvider`, `PromptRenderer` (`StrictUndefined`), `LLMService` (`complete_text`, `complete_json` with 1 repair retry), templates in `backend/app/llm/prompts/*.j2`, template render unit test.
2. Models + migration: `chat_sessions`, `chat_messages`.
3. Chat service & routes (`POST/GET /api/chat/sessions`, `GET /api/chat/sessions/{id}`, `POST /api/chat/sessions/{id}/messages` using `services/chat/prompt_builder.py` + `chat_system.j2`, history capped at `CHAT_HISTORY_MESSAGES`).
4. Story service & route (`POST /api/stories` with `{genre, word_count=8, word_ids?}`): selects due/low-mastery deck words if none provided, prompts LLM to mark target words `**like this**`, validates with NLP that every target lemma appears, retries once with correction instruction if missing, returns story + `found` + `missing`.

**Frontend:**
1. Chat page (session list, thread, auto-growing textarea with Enter/Shift+Enter, typing indicator, error toast + retry, `renderMarked()` + `wordCapture.js` saving message sentence as `context_sentence`).
2. Story page (genre select, word count, optional picker, highlighted double-clickable output).
3. Demo-mode badge in header when `LLM_PROVIDER=mock`.

Tests + Gate + Report + Commit → immediately start P2a.

### P2a: Calibration & Mastery Tracking
**Backend:**
1. Migration: add `cefr_estimate` and `calibrated_at` to `users`.
2. Calibration (`services/vocab/calibration.py`): seed 3 rich A2–C2 passages in `data/seeds/calibration_passages.json` (plus optional importer helper if Kaggle `cefr-levelled-english-texts` CSV is placed in `data/raw/`). `POST /api/calibration/{session_id}/submit` saves unknown lemmas as `learning` (`source=calibration`), records remaining content words as `known`, estimates approximate CEFR using real `dictionary_entries.cefr_level` labels (falling back to Zipf bands when unlabeled). Label as approximate everywhere.
3. Targets & Mastery (`services/vocab/tracking.py`): endpoint to toggle `is_target` (configurable cap, default 20). After every user chat message, extract lemmas/phrases matching user's `learning`/target words. **Meta-question guard:** skip mastery credit on short messages (< 4 words) or definitional questions (`"what does ... mean"`, `"meaning of ..."`, `"how do you use ..."`). Otherwise update `mastery_weight += (1 - mastery_weight) * MASTERY_GAIN`, set `last_used_at`, record `meta.used_targets`, and apply an implicit `Good` review via `scheduler.py` ONLY if no implicit review occurred within `IMPLICIT_REVIEW_COOLDOWN_HOURS` (default 12), logged with `kind=implicit_chat`.

**Frontend:**
1. Calibration screen (clear instructions, tappable words, submit, approximate CEFR result + saved words).
2. Chat displays `"used: word"` chips under user messages; Words page & word modal add mastery bar and target pin toggle.

Tests + Gate + Report + Commit → immediately start P2b.

### P2b: Suggestion Card, Synonym Contrast, Mental Scene & TTS
**Backend:**
1. Suggestions (`services/chat/suggestions.py`): (a) deterministic pool of up to 10 candidates (pinned targets first, then lowest mastery/soonest due, excluding recently used words); (b) `GET /api/chat/sessions/{id}/suggestions` makes one fast-tier JSON LLM call (`suggest_words.j2`) picking 3–5 words + short hints, validates subset of pool, falls back cleanly to top 5 with `source: "fallback"` on any error.
2. `POST /api/words/{lemma}/contrast`: compares against `compare_with` or WordNet synonyms + stored collocations; smart-tier validated JSON covering register, tone, collocations, and example sentences.
3. `POST /api/words/{lemma}/scene`: vivid mental scene + visualization prompts (validated JSON).

**Frontend:**
1. Suggestion card above chat input (fetched asynchronously after assistant reply renders): chips with hints, click opens modal, insert appends to input, pin toggle, dismiss until next reply, deck target picker.
2. Word modal v2: "Contrast synonyms" and "Picture it" actions with loading/error states.
3. `core/tts.js`: wraps `speechSynthesis` (voice, rate, persistent auto-play toggle in `localStorage`), speaker button on every assistant message, graceful degradation when unsupported.

Tests + Gate + Report + Commit → immediately start P3a.

### P3a: Subtitle & Text Importer (CEFR *i+1* Scoring)
**Backend:**
1. `nlp/subtitles.py`: parses `.srt` via `pysrt` (with tested regex fallback for malformed files) and `.txt`; strips cue numbers, timestamps, HTML/italic/ASS tags, speaker labels (`JOHN:`), bracketed/parenthesized cues, music notes; rejoins split sentences; drops consecutive duplicates; handles UTF-8 / UTF-8-SIG / Latin-1 defensively and reports encoding.
2. `services/media/scoring.py`: runs `TextAnalyzer`, drops lemmas already in `user_words` (any status), scores remaining words with **Krashen *i+1* CEFR-aware weighting** (peak weight for `user_cefr` and `user_cefr + 1` when `cefr_level` is known; smooth fallback to Zipf 3.0–4.5 middle-band weight when null) × `log(1 + count_in_film)`. Returns top N (default 30) with lemma, POS, count, zipf, cefr_level, context_sentence, and short definition.
3. Tables + migration: `media_sources`, `media_words`. Endpoints: `POST /api/media` (A8 upload rules, UUID filename, `MAX_UPLOAD_MB`), `GET /api/media`, `GET /api/media/{id}`, `POST /api/media/{id}/add-words` (adds chosen words with `source=srt`, `source_ref_id`, `context_sentence`), `DELETE /api/media/{id}`.

**Frontend:**
Import page: drag-and-drop/file picker, title & kind fields, upload state, preview table (checkboxes, top 25 preselected, word/POS/CEFR-or-freq badge/count/highlighted context sentence), "Add selected to deck", list of previous imports.

Tests + Gate + Report + Commit → immediately start P3b.

### P3b: Film Theme Summary, Media Chat & Custom Characters
**Backend:**
1. `POST /api/media/{id}/summarize`: evenly spaced chunk condensation up to configurable word budget, wrapped in `<untrusted_text>`, one smart-tier LLM call returning validated JSON `{synopsis, themes, tone, key_characters}` saved to `media_sources.summary`.
2. Tables + migration: `characters` (`id`, `user_id` nullable for built-ins, `name`, `profile` JSON validated by `CharacterProfile`), plus `character_id` and `media_source_id` on `chat_sessions`. Seed 3 idempotent built-in characters from `data/seeds/characters.json` (patient tutor, witty film-buff, no-nonsense coach). CRUD endpoints (prevent deleting built-ins).
3. Extend `services/chat/prompt_builder.py` to compose base rules + character profile + user CEFR + target words + media summary & selected film words.

**Frontend:**
1. Import page: "Summarize" and "Chat about this" buttons.
2. Characters page: card grid, create/edit form, `speechSynthesis.getVoices()` voice picker with preview button (language fallback documented), delete custom only. Chat page gets character selector and applies character TTS voice settings.

Tests + Gate + Report + Commit → immediately start P3c.

### P3c: Cached Editable AI Images & Rich Media Word Modal
**Backend:**
1. `ImageProvider` interface: `OpenAICompatImageProvider` + `PlaceholderImageProvider` (generates clean, properly XML-escaped labeled SVG so zero-key mode works cleanly).
2. Table + migration: `word_images` (unique on `(lemma, prompt_hash)`) + `chosen_image_id` on `user_words`. Cache files under generated UUID names in `data/cache/images/` served via route. Default prompt template from word + definition. Endpoints to get, generate/regenerate with custom prompt, and select image.

**Frontend:**
Word modal v3 with tabs: **Definition**, **Context**, **Watch**, **Image**.
- **Watch:** `components/youglish.js` gated by `YOUGLISH_ENABLED`, embedding YouGlish widget with clean fallback link ("Open in YouGlish") when offline/blocked.
- **Image:** displays image, editable prompt input, "Regenerate" button, loading/error states, placeholder-provider notice.

Tests + Gate + Report + Commit → immediately start P4a.

### P4a: Silent Fault Analytics, Drills & Milestones
**Backend:**
1. Fixed `ErrorCategory` enum (`preposition`, `article`, `verb_tense`, `subject_verb_agreement`, `word_choice`, `collocation`, `word_order`, `plural_countable`, `spelling`, `register`, `other`).
2. Tables + migration: `error_logs`, `error_category_stats`, `milestones`.
3. Silent background analysis (`services/faults/analyzer.py`): triggered via `FastAPI BackgroundTasks` after chat reply returns, opens its own DB session, writes via `write_transaction()` (`BEGIN IMMEDIATE` retry). Calls smart-tier LLM (`fault_analysis.j2`) for validated JSON list of `{category, original_span, correction, explanation, related_lemma?}`. Skips short messages. Never affects chat latency or response.
4. Mastery penalty: multiplicative penalty on `user_words.mastery_weight` when `related_lemma` matches a user word.
5. Stats & Milestones (`services/faults/stats.py` — pure decision functions): tracks occurrences and clean messages since last error per category. Fires one-time `milestones` row when `occurrences >= MILESTONE_MIN_OCCURRENCES` (3) and `clean_streak >= MILESTONE_CLEAN_MESSAGES` (15).
6. Drills (`services/faults/drills.py`): built from real stored `error_logs` — `fix_sentence` (normalized grading + optional LLM judge) and `choose_correct` (LLM distractors, validated JSON). Endpoints: `/api/faults/summary`, `/api/faults/drills`, `/api/faults/drills/{id}/answer`.

**Frontend:**
Faults page: recurring categories (pure CSS bars), recent mistakes table, interactive drill player with immediate feedback & score, milestones showcase.

Tests + Gate + Report + Commit → immediately start P4b.

### P4b: Fast Vector-Backed Word Map
**Backend:**
1. `services/wordmap/`: builds graph capped at `WORDMAP_MAX_NODES` (60) combining:
   - WordNet synonyms (strong), antonyms/hypernyms/hyponyms (medium).
   - Co-occurrence from user's stored context sentences and chat messages (medium).
   - **Fast spaCy vector similarity (weak):** precompute a normalized `float32` NumPy matrix of the user's deck + top ~15,000 dictionary words from `en_core_web_md` vectors, cached on disk at `data/cache/word_vectors.npz` and in memory; compute top-K cosine similarity via a single `matrix @ vec` dot product (never per-word `token.similarity()` loops).
   - LRU cache per `(lemma, depth, max_nodes)`.
2. `GET /api/wordmap/{lemma}?depth=1|2&max_nodes=` returning `{nodes: [{id, label, in_deck, mastery}], edges: [{source, target, type, strength}]}`.

**Frontend:**
1. `scripts/fetch_vendor_assets.py` downloads a pinned Cytoscape.js UMD build into `frontend/static/vendor/cytoscape.min.js` (run it now; commit the vendored file).
2. `components/graphView.js`: force-directed layout, color-coded edge types + legend, node color by deck status, node size by mastery, click opens word modal, double-click re-centers.
3. Word Map page (search + depth toggle) AND "Related" tab inside Word Modal (compact depth-1, max 20 nodes).

Tests + Gate + Report + Commit → immediately start P4c.

### P4c: Phonetics Mastery Page
**Backend:**
1. Seed files in `data/seeds/phonetics/`: `arpabet_ipa.json`, `simple_symbols.json` (IPA → friendly respelling + example word), `minimal_pairs.json` (40+ curated pairs grouped by contrast). Document sources & limitations.
2. `services/phonetics/`: `get_pronunciation(word)` (IPA from `cmudict`, simplified respelling, phoneme list, clean not-found path), `symbol_match` drill generator, and `minimal_pair` drill generator (with optional `cmudict` 1-phoneme-diff expansion filtered by Zipf). Routes under `/api/phonetics/`.

**Frontend:**
Phonetics page: grouped vowels/consonants IPA chart, persistent IPA vs. simple-symbols toggle (`localStorage`), click symbol to hear example via browser TTS & view examples, both interactive drills with scoring, explicit note that browser TTS is used and pronunciation scoring is out of scope.

Tests + Gate + Report + Commit → immediately start FINAL.

### FINAL: Full Hardening, Verification & Handover (No New Features)
1. Run `python scripts/check_gate.py --phase FINAL` and fix EVERY violation (banned patterns, file/function length limits, layering imports, unused imports/packages).
2. Dependency hygiene: ensure `requirements.txt` and `requirements-dev.txt` match actual imports with pinned versions; generate/verify `THIRD_PARTY_NOTICES.md` from installed metadata + dataset sources.
3. Demo data script: build and test `scripts/seed_dev_data.py` populating realistic demo deck words, sample chat, sample public-domain import, and sample faults (labeled clearly as demo data).
4. Fresh-setup verification: run migrations on a fresh temp SQLite DB, build starter dictionary, seed demo data, run full `pytest -q`, `ruff check .`, `ruff format --check .`, `scripts/check_gate.py --phase FINAL`, and full `scripts/smoke_test.py --phase FINAL` covering EVERY page route and API group. Test Docker build if Docker daemon is available.
5. Complete all docs accurately: `README.md` (including how to drop Kaggle `oxford-english-vocabulary-with-ipa-and-collocations`, `10-000-english-words-cerf-labelled`, `cefr-levelled-english-texts`, and Kaikki JSONL into `data/raw/` and run the importers, plus full `.env` config table, quick start, security/privacy notes), `ARCHITECTURE.md` (with Mermaid request flow), `API.md`, `DATA_MODEL.md`, `MANUAL_QA.md`, `DECISIONS.md` (including "Proposed, not built"), `PROGRESS.md`, and `docs/reports/FINAL.md`.
6. Final git commit and print a clean executive summary showing:
   - All 12 phases completed + commit count
   - Real output of `pytest -q`, `ruff check .`, `scripts/check_gate.py --phase FINAL`, and `scripts/smoke_test.py --phase FINAL`
   - Exact PowerShell command to launch Lexidia immediately (`python scripts/run_dev.py`)
   - Any honest limitations or unverified items (e.g., if Docker was unavailable).

BEGIN NOW AT PHASE P0 AND DO NOT STOP UNTIL FINAL IS COMPLETE.