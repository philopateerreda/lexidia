# P3a implementation report

## Summary

Implemented and verified Lexidia P3a: `.srt`/`.txt` media importer (`nlp/subtitles.py`) using `pysrt` with regex fallback, defensive UTF-8 / UTF-8-SIG / Latin-1 decoding, Krashen *i+1* CEFR-aware vocabulary scoring (`services/media/scoring.py`) with smooth Zipf 3.0–4.5 fallback, `media_sources` / `media_words` migration `20261207_0005`, UUID upload storage under `data/uploads/`, and the Import web page (`/media`).

`python scripts/check_gate.py --phase P3a` passed with 0 static violations, Ruff clean across 150 files, and **113 passed** tests. `python scripts/smoke_test.py --phase P3a` verified `/media`, secure upload, word extraction, adding words (`source=srt`), deletion, and 404s for P3b+ routes.

## New/changed files

- **NLP subtitles:** `backend/app/nlp/subtitles.py`.
- **Models & migration:** `backend/app/models/media.py`, `backend/migrations/env.py`, `backend/migrations/versions/20261207_0005_create_media.py`.
- **Schemas, services & routes:** `backend/app/core/constants.py`, `backend/app/schemas/media.py`, `backend/app/services/media/{__init__,scoring,service}.py`, `backend/app/api/routes/media.py`, `backend/app/web/pages.py`, `backend/app/main.py`.
- **Frontend:** `frontend/templates/layouts/base.html`, `frontend/templates/pages/media.html`, `frontend/static/css/pages/media.css`, `frontend/static/js/core/api.js`, `frontend/static/js/pages/media.js`.
- **Tests & smoke:** `tests/fixtures/media/sample.srt`, `tests/unit/{test_subtitles,test_media_scoring,test_frontend_sources}.py`, `tests/integration/{test_media_api,test_migrations,test_health,test_pages,test_words_review_api}.py`, `scripts/smoke_test.py`.
- **Docs:** `docs/{API,DATA_MODEL,DECISIONS,PROGRESS}.md`, `docs/reports/P3a.md`.

## Real verification output

Command: `python scripts/check_gate.py --phase P3a`

```text
Static gate: 0 violation(s)
All checks passed!
150 files already formatted
113 passed, 1 warning in 24.55s
Gate P3a: PASS
```

Command: `python scripts/smoke_test.py --phase P3a`

```text
{"llm_provider": "mock", "spacy_model_loaded": true, "status": "ok", "version": "0.1.0"}
P3a media upload, i+1 scoring, word addition, deletion, and future 404s verified
Smoke P3a: PASS
```

## Acceptance checklist

- [x] `pysrt` parsing with tested regex fallback for malformed `.srt` and `.txt` support.
- [x] Strips cue numbers, timestamps, HTML/ASS tags, speaker labels, brackets/parens, music notes; rejoins split sentences; drops consecutive duplicates; reports UTF-8 / UTF-8-SIG / Latin-1 encoding.
- [x] Krashen *i+1* CEFR scoring (`user_cefr` & `user_cefr + 1` peak) with smooth Zipf 3.0–4.5 fallback × `log(1 + count)`, dropping words already in `user_words`.
- [x] Secure uploads (`.srt`/`.txt` only, `MAX_UPLOAD_MB` enforced, UUID filenames in `data/uploads/`).
- [x] Migration `20261207_0005` (`media_sources`, `media_words`) without later-phase summary/character columns.
- [x] Import UI with drag-and-drop, preview table (top 25 preselected), highlighted context, Add selected to deck (`source=srt`), and previous imports management.
