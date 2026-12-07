# P2b implementation report

## Summary

Implemented and verified Lexidia P2b: chat word suggestion cards (`suggest_words.j2`), smart-tier synonym contrast (`word_contrast.j2`), smart-tier mental scene imagery (`word_scene.j2`), and browser Web Speech API text-to-speech (`core/tts.js`) with auto-play and speed persistence.

`python scripts/check_gate.py --phase P2b` passed with 0 static violations, Ruff lint/format clean across 139 files, and **104 passed** pytest tests. `python scripts/smoke_test.py --phase P2b` verified all routes, suggestion generation, contrast/scene endpoints, `/static/js/core/tts.js`, and 404s for P3a+ routes.

## New/changed files

- **Prompts & mock LLM:** `backend/app/llm/prompts/{suggest_words,word_contrast,word_scene}.j2`, `backend/app/llm/providers/mock.py`.
- **Schemas & services:** `backend/app/schemas/{chat,insights}.py`, `backend/app/services/chat/suggestions.py`, `backend/app/services/vocab/insights.py`.
- **Routes:** `backend/app/api/routes/{chat,words}.py`.
- **Frontend:** `frontend/static/js/core/tts.js`, `frontend/templates/pages/chat.html`, `frontend/static/css/pages/chat.css`, `frontend/static/js/pages/chat.js`, `frontend/templates/partials/word_modal.html`, `frontend/static/css/components/modal.css`, `frontend/static/js/components/wordModal.js`.
- **Tests & smoke:** `tests/unit/{test_llm_service,test_p2b_suggestions_insights,test_frontend_sources}.py`, `tests/integration/{test_p2b_api,test_health,test_words_review_api}.py`, `scripts/smoke_test.py`.
- **Docs:** `docs/{API,DECISIONS,PROGRESS}.md`, `docs/reports/P2b.md`.

## PowerShell run commands

```powershell
python scripts/check_gate.py --phase P2b
python scripts/smoke_test.py --phase P2b
```

## Real verification output

Command: `python scripts/check_gate.py --phase P2b`

```text
Static gate: 0 violation(s)
All checks passed!
139 files already formatted
104 passed, 1 warning in 20.75s
Gate P2b: PASS
Verified layout, AST, layering, FSRS, frontend, ruff, format, and pytest.
```

Command: `python scripts/smoke_test.py --phase P2b`

```text
{"llm_provider": "mock", "spacy_model_loaded": true, "status": "ok", "version": "0.1.0"}
P2b suggestions, synonym contrast, mental scene, TTS asset, and future 404s verified
Smoke P2b: PASS
```

Every `.js` module also passed `node --check`.

## Acceptance checklist

- [x] Deterministic candidate pool up to 10 learning words (pinned targets first, lowest mastery/soonest due, excluding recently used chat targets).
- [x] `GET /api/chat/sessions/{id}/suggestions` fast-tier JSON selection validated against pool with clean `source: "fallback"` fallback on provider/parse error.
- [x] `POST /api/words/{lemma}/contrast` combining custom comparison or WordNet synonyms + stored collocations.
- [x] `POST /api/words/{lemma}/scene` returning vivid mental scene and visualization prompts.
- [x] Chat suggestion card above input (modal open, insert into composer, pin toggle, dismiss until next reply, deck target picker).
- [x] Word modal v2 contrast & scene controls with loading/error states.
- [x] `core/tts.js` persistent auto-play/rate wrapper + assistant reply speaker buttons + graceful fallback when speech is unavailable.

## Decisions/deviations

- Recorded D026 in `docs/DECISIONS.md` (NLTK WordNet search path includes both `DATA_DIR/cache/nltk_data` and `PROJECT_ROOT/data/cache/nltk_data` with `LookupError` safe guard).
- Interactive browser rendering check for P2b/P3/P4 UI controls is scheduled in the pre-FINAL full browser verification pass; Docker daemon remains unavailable on host.
