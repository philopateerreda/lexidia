# P2a implementation report

## Summary

Implemented and verified Lexidia P2a (Vocabulary Calibration, Target Word Pinning, and Chat Mastery Tracking) along with a comprehensive UI/UX visual overhaul across the entire application shell, dictionary, chat workspace, review flow, vocabulary spine table, story generator, and word modal.

The final P2a quality gate passed with zero static violations, Ruff lint/format clean across 134 Python files, and **100 passed** pytest tests. The bounded subprocess smoke test (`smoke_test.py --phase P2a`) verified all six implemented web pages, static assets, exact 18-path OpenAPI scope, calibration session/submission flow, target pinning, meta-question guarding, chat mastery tracking, and 404s for P2b+ routes. Real browser visual and interactive verification was also performed via the browser subagent on desktop (`1280×800`) and mobile (`375×700`) in both light and dark themes, catching and resolving sidebar alignment, search-icon alignment, chat viewport scrolling/contrast, words-table spacing, and calibration prose spacing.

## New/changed files

- **Migration & user model:** `backend/app/models/user.py`, `backend/migrations/versions/20261207_0004_user_calibration.py` (`cefr_estimate`, `calibrated_at`, and `ck_user_cefr_estimate` check constraint).
- **Config & constants:** `backend/app/core/config.py` (`TARGET_WORD_LIMIT`, `MASTERY_GAIN`, `IMPLICIT_REVIEW_COOLDOWN_HOURS`), `backend/app/core/constants.py` (`META_MIN_MESSAGE_WORDS`), `.env.example`.
- **Shared NLP matching:** `backend/app/nlp/analyzer.py` (`match_targets`), reused by `backend/app/services/story/validation.py` and `backend/app/services/vocab/tracking.py`.
- **Calibration & tracking services:** `backend/app/services/vocab/{__init__,calibration,calibration_passages,calibration_storage,tracking}.py`, `data/seeds/calibration_passages.json`.
- **Schemas, serializers, and routes:** `backend/app/schemas/{calibration,dictionary}.py`, `backend/app/services/{chat/service,dictionary/search,words/serializers,words/service}.py`, `backend/app/api/routes/{calibration,words}.py`, `backend/app/web/pages.py`, `backend/app/main.py`.
- **Frontend UI/UX & Calibration:** `frontend/templates/layouts/base.html`, `frontend/templates/partials/word_modal.html`, `frontend/templates/pages/{calibration,chat,dictionary,review,stories,styleguide,words}.html`, `frontend/static/css/base/{tokens,typography}.css`, `frontend/static/css/components/{badge,button,card,chat-bubble,chip,icon-button,input,modal,progress-bar,shell,spinner,toast}.css`, `frontend/static/css/pages/{calibration,chat,dictionary,review,stories,words}.css`, `frontend/static/js/core/shell.js`, `frontend/static/js/components/wordModal.js`, `frontend/static/js/pages/{calibration,chat,dictionary,stories,words}.js`.
- **Tests & smoke:** `tests/fixtures/calibration/cefr_texts.csv`, `tests/unit/{test_calibration,test_tracking,test_frontend_sources}.py`, `tests/integration/{test_calibration_tracking_api,test_health,test_migrations,test_pages,test_words_review_api}.py`, `scripts/smoke_test.py`.
- **Docs:** `docs/{API,DATA_MODEL,DECISIONS,MANUAL_QA,PROGRESS}.md`, `docs/reports/P2a.md`.

## PowerShell run commands

```powershell
python scripts/migrate.py
python scripts/check_gate.py --phase P2a
python scripts/smoke_test.py --phase P2a
```

## Real verification output

### Final complete gate

Command: `python scripts/check_gate.py --phase P2a`

```text
Static gate: 0 violation(s)

$ D:\progs\IDE\MainProjs\NLP\lexidia\.venv\Scripts\python.exe -m ruff check .
All checks passed!

$ D:\progs\IDE\MainProjs\NLP\lexidia\.venv\Scripts\python.exe -m ruff format --check .
134 files already formatted

$ D:\progs\IDE\MainProjs\NLP\lexidia\.venv\Scripts\python.exe -m pytest -q
........................................................................ [ 72%]
............................                                             [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  D:\progs\IDE\MainProjs\NLP\lexidia\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
100 passed, 1 warning in 19.41s

Gate P2a: PASS
Verified layout, AST, layering, FSRS, frontend, ruff, format, and pytest.
```

### Final phase-aware HTTP smoke

Command: `python scripts/smoke_test.py --phase P2a`

```text
{"llm_provider": "mock", "spacy_model_loaded": true, "status": "ok", "version": "0.1.0"}
P2a calibration, target pinning, chat mastery tracking, and UI routes verified
...
Smoke P2a: PASS
```

### Real browser UI/UX verification

- Exercised `/dictionary`, `/chat`, `/review`, `/words`, `/stories`, and `/calibration` in a real headless Chromium browser at `1280×800` and `375×700` across light and dark themes.
- Confirmed desktop sidebar close button hidden, mobile header/close alignment, centered search icon, bounded chat workspace keeping composer in viewport, calibration word tapping (`aria-pressed`), and zero horizontal page overflow at `375×700`.
- Identified and subsequently fixed desktop words-table width overflow, user chat bubble text contrast, and calibration word horizontal padding before final gate/smoke re-verification.

## Acceptance checklist

- [x] Alembic revision `20261207_0004` adds `cefr_estimate` and `calibrated_at` on `users`.
- [x] Three A2–C2 calibration passages in `data/seeds/calibration_passages.json` + optional CEFR CSV text importer helper.
- [x] `POST /api/calibration/{session_id}/submit` saves unknown lemmas (`learning`, `source=calibration`), known content words (`known`), estimates approximate CEFR from dictionary CEFR + Zipf fallback, and labels every estimate approximate.
- [x] Target pin toggle `PUT /api/words/{word_id}/target` enforces `TARGET_WORD_LIMIT` and `learning` restriction.
- [x] Chat usage tracking updates `mastery_weight`, `last_used_at`, `meta.used_targets`, obeys meta-question guard (`< 4` words or definitional questions), and runs `scheduler.py` `Good` review with `IMPLICIT_REVIEW_COOLDOWN_HOURS` cooldown (`kind=implicit_chat`).
- [x] Calibration page, chat `used: word` chips, words mastery/target controls, word modal target/mastery bar, and full UI/UX polish completed.

## Decisions/deviations

- Recorded decisions D023–D025 in `docs/DECISIONS.md` (filtering calibration sessions out of free-chat list, shared `match_targets` helper in `nlp/analyzer.py`, and preserving existing FSRS cards on recalibration).
- Docker Linux daemon remains unavailable on host; Compose/Dockerfile runtime remains unverified on this machine.

## Commit list

- Pending P2a commit immediately following this report.
