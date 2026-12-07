# P3b implementation report

## Summary

Implemented and verified Lexidia P3b: smart-tier film/text theme summarization (`POST /api/media/{id}/summarize`) with evenly spaced chunk condensation within `MEDIA_SUMMARY_WORD_BUDGET`, Alembic revision `20261207_0006` (`characters`, `media_sources.summary`, and `chat_sessions.character_id` / `media_source_id`), three seeded built-in characters (`data/seeds/characters.json`), custom character CRUD (preventing deleting or modifying built-ins), extended context-aware chat prompt builder, and full frontend integration on Import, Characters, and Chat pages.

`python scripts/check_gate.py --phase P3b` passed with 0 static violations, Ruff clean across 159 files, and **119 passed** tests. `python scripts/smoke_test.py --phase P3b` verified all routes, built-in character protection, custom CRUD, media summarize, media-grounded chat, and future-route 404s.

## New/changed files

- **Seeds, models, migration:** `data/seeds/characters.json`, `backend/app/models/{character,chat,media}.py`, `backend/migrations/env.py`, `backend/migrations/versions/20261207_0006_characters_media_summary.py`.
- **LLM & prompts:** `backend/app/llm/prompts/{media_summary,chat_system}.j2`, `backend/app/llm/providers/mock.py`.
- **Schemas, services, routes:** `backend/app/core/config.py`, `backend/app/schemas/{character,chat,media}.py`, `backend/app/services/characters/{__init__,service}.py`, `backend/app/services/media/{service,summary}.py`, `backend/app/services/chat/{prompt_builder,serializers,service}.py`, `backend/app/api/routes/{characters,chat,media}.py`, `backend/app/web/pages.py`, `backend/app/main.py`.
- **Frontend:** `frontend/templates/layouts/base.html`, `frontend/templates/pages/{characters,chat,media}.html`, `frontend/static/css/pages/{characters,chat,media}.css`, `frontend/static/js/pages/{characters,chat,media}.js`.
- **Tests & smoke:** `tests/unit/{test_llm_service,test_p3b_characters_media,test_frontend_sources}.py`, `tests/integration/{test_p3b_api,test_migrations,test_health,test_pages,test_words_review_api}.py`, `scripts/smoke_test.py`.
- **Docs:** `docs/{API,DATA_MODEL,PROGRESS}.md`, `docs/reports/P3b.md`, `.env.example`.

## Real verification output

Command: `python scripts/check_gate.py --phase P3b`

```text
Static gate: 0 violation(s)
All checks passed!
159 files already formatted
119 passed, 1 warning in 28.83s
Gate P3b: PASS
```

Command: `python scripts/smoke_test.py --phase P3b`

```text
{"llm_provider": "mock", "spacy_model_loaded": true, "status": "ok", "version": "0.1.0"}
P3b media summary, characters CRUD, media chat, and future 404s verified
Smoke P3b: PASS
```

## Acceptance checklist

- [x] `POST /api/media/{id}/summarize` condenses evenly spaced chunks up to `MEDIA_SUMMARY_WORD_BUDGET` inside `<untrusted_text>`, calls smart-tier JSON summary, and saves to `media_sources.summary`.
- [x] `20261207_0006` adds `characters`, `media_sources.summary`, `chat_sessions.character_id`, and `chat_sessions.media_source_id`.
- [x] Idempotent seeding of 3 built-in characters (`Maya`, `Julian`, `Elena`) and full CRUD preventing deletion/editing of built-ins.
- [x] `prompt_builder.py` composes base rules, character profile, user CEFR, target words, and media summary/vocabulary.
- [x] Import page "Summarize" and "Chat about this" actions, Characters page with `speechSynthesis.getVoices()` picker + preview, and Chat character selector applying character TTS settings.
