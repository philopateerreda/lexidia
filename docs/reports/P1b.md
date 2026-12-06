# P1b implementation report

## Summary

Implemented and verified Lexidia P1b completely, preserving the independently verified P0/P1a foundation and stopping before P2a. The application now has the full synchronous A6 LLM layer, persistent local-user free chat, marked story generation with real NLP target validation, and complete Chat and Stories browser workflows.

The final quality gate passed with zero static violations and 90 tests. The finite subprocess smoke test passed all old and new pages/APIs with isolated migrated/seeded data, the deterministic mock provider, and real spaCy/FSRS. Exactly one migration, `20261206_0003`, was added; the local database reached that head with its 2,000 definitions preserved and integrity `ok`. Legacy source remains read-only. No calibration, media, suggestion, character, or other later-phase route/table was added.

## New/changed files

- **LLM providers:** `backend/app/llm/providers/{base,openai_compat,mock,factory}.py` and package initializers. The frozen interface, synchronous OpenAI-compatible HTTP client, deterministic mock, and explicit factory contain no ORM/FastAPI dependency.
- **Prompts and service:** `backend/app/llm/{prompts,service}.py` and `backend/app/llm/prompts/{chat_system,story,story_correction,json_repair}.j2`. All templates have purpose/input/expected-output headers and render under `StrictUndefined`.
- **Chat persistence:** `backend/app/models/chat.py`, `backend/migrations/versions/20261206_0003_chat.py`, and model registration in `backend/migrations/env.py`. Only the frozen P1b columns, constraints, indexes, and cascades are present.
- **Chat application layer:** `backend/app/schemas/chat.py`, `backend/app/services/chat/{prompt_builder,serializers,service}.py`, and `backend/app/api/routes/chat.py`.
- **Story application layer:** `backend/app/schemas/story.py`, `backend/app/services/story/{selection,validation,service}.py`, and `backend/app/api/routes/stories.py`.
- **Core/app wiring:** `backend/app/core/config.py`, `backend/app/main.py`, `backend/app/web/pages.py`, and `.env.example` for provider/history configuration, provider injection, routers, and implemented pages.
- **Chat frontend:** `frontend/templates/pages/chat.html`, `frontend/static/js/pages/chat.js`, and `frontend/static/css/pages/chat.css`.
- **Story frontend:** `frontend/templates/pages/stories.html`, `frontend/static/js/pages/stories.js`, and `frontend/static/css/pages/stories.css`.
- **Shared frontend:** `frontend/templates/layouts/base.html`, `frontend/static/css/base/tokens.css`, and `frontend/static/js/components/{wordCapture,wordModal}.js`. Frozen token values are unchanged; capture now carries sentence context, provenance, and source reference IDs.
- **Verification:** `scripts/smoke_test.py`, `tests/llm_fakes.py`, `tests/unit/{test_llm_providers,test_llm_service,test_chat_prompt_builder,test_story_selection_validation,test_frontend_sources}.py`, and `tests/integration/{test_chat_story_api,test_health,test_migrations,test_pages,test_words_review_api}.py`.
- **Documentation:** `README.md`, `docs/{API,ARCHITECTURE,DATA_MODEL,MANUAL_QA,DECISIONS,PROGRESS}.md`, and this report.

All source files remain within the frozen root layout. No runtime database, external dataset, `.env`, credential, cache, or generated prose is intended for commit.

## PowerShell run commands

```powershell
python scripts/migrate.py
python scripts/check_gate.py --phase P1b
python scripts/smoke_test.py --phase P1b
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
```

JavaScript syntax was checked over every core/component/page module with `node --check` through the available Git Bash loop:

```bash
for file in frontend/static/js/core/*.js frontend/static/js/components/*.js frontend/static/js/pages/*.js; do
  node --check "$file" || exit 1
done
```

It produced no errors or output. Node was used only as a syntax checker, not as a frontend dependency or bundler.

## Real verification output

### Final complete gate

Command: `python scripts/check_gate.py --phase P1b`

```text
Static gate: 0 violation(s)

$ D:\progs\IDE\MainProjs\NLP\lexidia\.venv\Scripts\python.exe -m ruff check .
All checks passed!

$ D:\progs\IDE\MainProjs\NLP\lexidia\.venv\Scripts\python.exe -m ruff format --check .
123 files already formatted

$ D:\progs\IDE\MainProjs\NLP\lexidia\.venv\Scripts\python.exe -m pytest -q
........................................................................ [ 80%]
..................                                                       [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  D:\progs\IDE\MainProjs\NLP\lexidia\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
90 passed, 1 warning in 15.95s

Gate P1b: PASS
Verified layout, AST, layering, FSRS, frontend, ruff, format, and pytest.
```

The focused new provider/prompt/service/chat/story suite previously passed 46 tests. During development, a complete gate run found one stale P1a expectation that chat/story routes must remain absent. It was changed to require those P1b routes while retaining absence assertions for calibration/media/suggestion routes; the final complete gate above then passed. No current-scope test was removed, skipped, or weakened.

### Final phase-aware HTTP smoke

Command: `python scripts/smoke_test.py --phase P1b`

```text
{"llm_provider": "mock", "spacy_model_loaded": true, "status": "ok", "version": "0.1.0"}
P1b old/new pages, chat persistence, marked stories, APIs, and future 404s verified
...
Smoke P1b: PASS
```

The run exercised health and exact fourteen-path OpenAPI scope; root redirect; Dictionary, Review, Words, Chat, and Stories HTML; old/new static assets; FTS search and lemmatized/phrase lookup; idempotent word creation and filtered listing; four real FSRS due previews and a review; status/ignore/delete/counter regressions; chat create/list/message/detail, persisted user/assistant content and provider metadata, and unknown-session 404; automatic marked story generation containing `apple` and `take off`; real NLP found/missing results and selected-word data; explicit story ID ordering; and 404s for suggestions, calibration, media, characters, and test-mode styleguide. Uvicorn was terminated in `finally` and its isolated temporary directory removed.

### Local migration and integrity

Command: `python scripts/migrate.py`, followed by direct read-only SQLite inspection:

```text
Database migrated to head.
revision: 20261206_0003
definitions: 2000
user_words: 0
chat_sessions: 0
chat_messages: 0
integrity: ok
```

This upgraded the existing local database without rebuilding or replacing its dictionary. Fresh and repeated migration behavior, exact P1b chat columns, and preservation of earlier revisions are also covered by integration tests using disposable databases.

## Acceptance checklist

- [x] P0/P1a behavior and migrations preserved; exactly one new P1b Alembic revision, `20261206_0003`.
- [x] Frozen synchronous `LLMProvider.chat(...)` interface and independent NLP/LLM layering.
- [x] Synchronous OpenAI-compatible `/chat/completions` client with configurable URL, key, primary/fast/smart models, timeout, and maximum tokens.
- [x] Sanitized timeout, transport, non-200, malformed-JSON, and malformed-payload failures; no credential or response-body disclosure.
- [x] Deterministic offline mock with task-aware chat/story and schema-valid structured output.
- [x] StrictUndefined prompt renderer, documented templates, untrusted-text delimiters, and rendering tests for every template.
- [x] `complete_text`, Pydantic-validated `complete_json`, model tiers, configured tokens, capped history, and exactly one parse/schema repair retry.
- [x] Typed chat models with only P1b fields, ownership/cascade constraints, stable thread ordering, and accurate message counts.
- [x] Chat create/list/detail/message routes, persisted exchanges and metadata, honest 404/422/503 behavior, and no partial exchange on provider failure.
- [x] Provider calls occur outside SQLite write locks; successful user/assistant writes are atomic.
- [x] Story genre/default count/optional IDs, automatic due/low-mastery learning selection, explicit ordering/deduplication, and invalid/empty-selection errors.
- [x] Marked structured stories, real spaCy lemma/phrase validation, one missing-target correction, and truthful final found/missing/attempts data.
- [x] Complete Chat and Stories pages with sessions/picker/thread/output, keyboard sending, loading/empty/error/retry states, and validation feedback.
- [x] Safe marked rendering and double-click/1–3-word capture with sentence context and chat/story provenance.
- [x] `api.js` remains the sole fetch caller and `renderMarked()` the sole escaped `innerHTML`; no inline handlers, unsafe HTML, or new framework.
- [x] Extensive offline provider/prompt/JSON/history/chat/story/frontend tests, JavaScript syntax checks, and phase-aware finite subprocess smoke coverage.
- [x] Later-phase routes/tables remain absent; P2a was not started.
- [x] Required documentation updated with executed evidence and limitations.

## Decisions/deviations

- Provider calls are synchronous by specification. There is no implicit fallback from a failed configured external provider to mock output, which prevents fabricated success.
- Chat persists the full thread but sends only the system instruction plus latest configured history. Provider work finishes before `BEGIN IMMEDIATE`; ownership is rechecked inside the atomic write.
- Structured JSON repair and missing-target story correction are distinct single-retry policies. NLP validation is repeated on the corrected text, and unresolved targets remain in `missing`.
- Stories are returned but not persisted in P1b, as specified. No story table or later-phase chat column was introduced.
- Chat capture context is attached to the message body rather than its role label. Chat uses the message ID as `source_ref_id`; an unpersisted story has no story-row ID to reference.
- Additional layout/size tokens are additive; all frozen token values are unchanged. CSS breakpoints remain literal because CSS variables cannot be used in media-query conditions.
- `.venv` remains the documented P0 root-layout exception. Runtime databases and caches remain ignored.
- The stale P1a future-route assertion was advanced to the P1b boundary; no acceptance coverage was weakened.

## Unverified/limitations

- No built-in browser runner was available. Actual visual rendering, pointer/keyboard event execution, native dialog behavior, 360px layout, focus order, reduced-motion behavior, and WCAG contrast inspection were **not exercised in a browser**. HTML rendering, asset delivery, ES-module resolution, JavaScript syntax, API workflows, and static interaction contracts were verified. `docs/MANUAL_QA.md` contains the exact remaining checklist.
- No live OpenAI-compatible server or credentials were used. Provider request/payload/tier behavior and sanitized failures were tested offline with `httpx.MockTransport`; interoperability with a particular Ollama/OpenAI-compatible deployment remains unverified.
- One upstream Starlette test-client deprecation warning remains visible and unfiltered.
- Docker image build/runtime and remote CI remain unverified because the current Docker Linux daemon is unavailable and no remote run was performed.
- Story prose and chat quality from a real external model were not assessed. Deterministic mock behavior, prompt contracts, validation, correction, persistence, and error handling were assessed instead.

## Commit list

1. `2c39cb292347d1c503491f614df9feeb562174e3` — `feat: implement verified P0 foundation` (pre-existing).
2. `3064794` — `docs: add P0 verification report` (pre-existing).
3. `1c77602` — `feat: implement verified P1a dictionary and review` (pre-existing).
4. `feat: implement verified P1b llm chat and stories` — this phase implementation, tests, frontend, documentation, and this report. A commit cannot contain its own hash; the exact hash is supplied in the final handoff and available through `git log -1`.
