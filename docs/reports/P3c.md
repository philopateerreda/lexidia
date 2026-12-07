# P3c implementation report

## Summary

Implemented and verified Lexidia P3c: pluggable `ImageProvider` abstraction (`PlaceholderImageProvider` with XML-escaped SVG output and synchronous `OpenAICompatImageProvider` calling `{IMAGE_BASE_URL}/images/generations`), Alembic revision `20261207_0007` (`word_images` + `user_words.chosen_image_id`), UUID disk caching in `data/cache/images/` keyed by `(lemma, prompt_hash)`, `context_sentence` lookup hydration, image endpoints (`GET/POST /api/words/{lemma}/images`, `PUT /api/words/{lemma}/images/{image_id}/select`, `GET /api/images/{image_id}/file`), and Word Modal v3 tabs (`Definition`, `Context`, `Watch` via `YOUGLISH_ENABLED`-gated `youglish.js` with external fallback link, and `Image` with editable prompt, cache hits, thumbnails, loading/error states, and placeholder banner).

`python scripts/check_gate.py --phase P3c` passed with 0 static violations, Ruff clean across 168 files, and **127 passed** tests. `python scripts/smoke_test.py --phase P3c` passed all live HTTP/API/page/cache checks and future-route 404 checks.

## New/changed files

- **Models, schemas & migration:** `backend/app/models/{image,word}.py`, `backend/migrations/env.py`, `backend/migrations/versions/20261207_0007_word_images.py`, `backend/app/schemas/{images,dictionary}.py`, `backend/app/services/dictionary/search.py`.
- **Services, providers & routes:** `backend/app/services/images/{__init__,providers,service}.py`, `backend/app/api/routes/images.py`, `backend/app/main.py`.
- **Frontend:** `frontend/templates/layouts/base.html`, `frontend/templates/partials/word_modal.html`, `frontend/static/css/components/modal.css`, `frontend/static/js/components/{youglish,wordModal}.js`.
- **Tests & smoke:** `tests/unit/{test_images,test_frontend_sources}.py`, `tests/integration/{test_p3c_images_api,test_migrations,test_health,test_pages}.py`, `scripts/smoke_test.py`.
- **Docs:** `docs/{API,DATA_MODEL,PROGRESS}.md`, `docs/reports/P3c.md`.

## Real verification output

Command: `python scripts/check_gate.py --phase P3c`

```text
Static gate: 0 violation(s)
All checks passed!
168 files already formatted
127 passed, 1 warning in 33.60s
Gate P3c: PASS
```

Command: `python scripts/smoke_test.py --phase P3c`

```text
{"llm_provider": "mock", "spacy_model_loaded": true, "status": "ok", "version": "0.1.0"}
P3c images caching/selection, Watch/Context modal wiring, and future 404s verified
Smoke P3c: PASS
```

Command: `python scripts/migrate.py`

```text
Database migrated to head.
```

## Limitations

- OpenAI-compatible remote image generation is verified offline with `httpx.MockTransport`; live third-party image APIs and live network YouGlish embed streaming were not exercised without external credentials/traffic. Browser visual inspection will be covered during the consolidated pre-FINAL verification pass.

## Acceptance checklist

- [x] `ImageProvider` supports offline XML-escaped SVG `PlaceholderImageProvider` and synchronous `OpenAICompatImageProvider`.
- [x] `word_images` + `user_words.chosen_image_id` added cleanly in `20261207_0007_word_images.py`; files cached by UUID under `data/cache/images/` with SHA-256 prompt deduplication.
- [x] `GET /api/words/{lemma}/images`, `POST /api/words/{lemma}/images`, `PUT /api/words/{lemma}/images/{image_id}/select`, and `GET /api/images/{image_id}/file` enforce normalization, path-traversal safety, and deck ownership.
- [x] Word Modal v3 provides accessible tabs (`Definition`, `Context`, `Watch`, `Image`), saved sentence display, `YOUGLISH_ENABLED`-gated YouGlish wrapper with external link fallback, and editable prompt + thumbnail selection UI.
