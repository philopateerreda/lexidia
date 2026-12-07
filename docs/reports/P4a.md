# P4a implementation report

## Summary

Implemented and verified Lexidia P4a: fixed `ErrorCategory` enum (`11` categories), Alembic revision `20261207_0008` (`error_logs`, `error_category_stats`, `milestones`), silent background fault analysis triggered after chat responses via `FastAPI BackgroundTasks` opening dedicated sessions (`BEGIN IMMEDIATE` via `write_transaction`), multiplicative mastery penalty (`MASTERY_PENALTY_FACTOR=0.75`), pure streak/milestone decision functions (`MILESTONE_MIN_OCCURRENCES=3`, `MILESTONE_CLEAN_MESSAGES=15`), personalized `fix_sentence` + `choose_correct` drills built from stored error logs, `/api/faults/*` endpoints, and the `/faults` Faults dashboard UI.

`python scripts/check_gate.py --phase P4a` passed with 0 static violations, Ruff clean across 178 files, and **134 passed** tests. `python scripts/smoke_test.py --phase P4a` verified background fault extraction, drills, summary, page assets, and future-route 404s.

## New/changed files

- **Constants, models, schemas & migration:** `backend/app/core/constants.py`, `backend/app/models/faults.py`, `backend/migrations/env.py`, `backend/migrations/versions/20261207_0008_fault_analytics.py`, `backend/app/schemas/faults.py`.
- **LLM & prompts:** `backend/app/llm/prompts/{fault_analysis,fault_drill_choices,fault_judge}.j2`, `backend/app/llm/providers/mock.py`.
- **Services & routes:** `backend/app/services/faults/{__init__,analyzer,drills,stats}.py`, `backend/app/api/routes/{chat,faults}.py`, `backend/app/web/pages.py`, `backend/app/main.py`.
- **Frontend:** `frontend/templates/layouts/base.html`, `frontend/templates/pages/faults.html`, `frontend/static/css/pages/faults.css`, `frontend/static/js/pages/faults.js`.
- **Tests & smoke:** `tests/unit/{test_faults,test_llm_service,test_frontend_sources}.py`, `tests/integration/{test_p4a_faults_api,test_migrations,test_health,test_pages,test_words_review_api}.py`, `scripts/smoke_test.py`.
- **Docs:** `docs/{API,DATA_MODEL,PROGRESS}.md`, `docs/reports/P4a.md`.

## Real verification output

Command: `python scripts/check_gate.py --phase P4a`

```text
Static gate: 0 violation(s)
All checks passed!
178 files already formatted
134 passed, 1 warning in 39.00s
Gate P4a: PASS
```

Command: `python scripts/smoke_test.py --phase P4a`

```text
{"llm_provider": "mock", "spacy_model_loaded": true, "status": "ok", "version": "0.1.0"}
P4a silent chat faults, streaks, drills, and future 404s verified
Smoke P4a: PASS
```

Command: `python scripts/migrate.py`

```text
Database migrated to head.
```

## Limitations

- Mock mode uses deterministic error-pattern detection rather than live external LLM inference; real external-provider fault classification quality depends on the configured smart-tier model. Browser visual inspection will be completed in the consolidated pre-FINAL verification pass.

## Acceptance checklist

- [x] `ErrorCategory` fixed 11-value enum enforced via schema and SQLite `CHECK` constraints across `error_logs`, `error_category_stats`, and `milestones`.
- [x] Background analyzer runs outside the chat response critical path via `BackgroundTasks` with a dedicated `SessionLocal()` session and `write_transaction()`.
- [x] Multiplicative mastery penalty updates `user_words.mastery_weight` when `related_lemma` matches a deck word; one-time milestone triggers at `>= 3` occurrences and `>= 15` clean messages.
- [x] Faults UI renders pure `<progress>` category bars, unlocked milestones, recent errors table with clickable Word Modal lemmas, and interactive `fix_sentence` + `choose_correct` drill player.
