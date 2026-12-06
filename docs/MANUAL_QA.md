# Manual QA

These checks supplement, but do not replace, the automated P0 gate and subprocess smoke test. Run commands from the repository root in PowerShell. Do not run a foreground server as part of automated verification; the manual launch below is explicitly interactive.

## 1. Clean setup and configuration

1. Create `.venv`, install `requirements-dev.txt`, copy `.env.example` to `.env`, and retain `LLM_PROVIDER=mock`.
2. Run `python scripts/setup_nlp_data.py` twice.
3. Expected both times: spaCy `en_core_web_md` loads with vector dimension 300, WordNet returns synsets for `learning`, and cmudict reports pronunciation data. The second run performs no unnecessary model installation.
4. Confirm `.env` is ignored and no API key is printed or committed.

## 2. Migration and default user

1. Remove or rename only a disposable test database, not a database containing needed data.
2. Set `DATABASE_URL` to that file and run `python scripts/migrate.py` twice.
3. Inspect it with SQLite. Expected tables: `users` and `alembic_version`; revision: `20261206_0001`.
4. Run the smoke test or interactively launch the app, then inspect `users`. Expected exactly one default row with `id=1`, `username=local`, and a non-null `created_at` after startup. Repeated startup must not duplicate it.
5. Confirm `PRAGMA foreign_keys` is `1`, `PRAGMA busy_timeout` is `30000`, journal mode is `wal`, and synchronous mode is `NORMAL` on an application connection.

## 3. Interactive HTTP checks

Run `python scripts/run_dev.py --no-reload` interactively, then use another terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
Invoke-WebRequest http://127.0.0.1:8000/docs
Invoke-WebRequest http://127.0.0.1:8000/openapi.json
```

Expected health payload:

```json
{"status":"ok","version":"0.1.0","llm_provider":"mock","spacy_model_loaded":true}
```

Expected OpenAPI application paths: only `/api/health`. Swagger UI loads. `/` and `/api/dictionary/search` return 404 with the standard error envelope. Stop the interactive server with Ctrl+C when finished.

## 4. Automated subprocess smoke test

```powershell
python scripts/smoke_test.py --phase P0
```

Expected final line: `Smoke P0: PASS`. The script selects a free port, uses a temporary database and mock provider, preloads real spaCy, checks health/OpenAPI/docs and future-route absence, then terminates the server and removes temporary files. Confirm no Uvicorn process remains if diagnosing an interruption.

## 5. NLP behavior

Use the real model, not a mock pipeline:

```powershell
.\.venv\Scripts\python.exe -c "from backend.app.nlp.analyzer import TextAnalyzer; r=TextAnalyzer().analyze('The cats were chasing mice. The cat slept.'); print(r)"
```

Check that output contains cleaned sentences, lowercase lemmas, POS labels, counts, observed forms, context, and numeric Zipf frequencies. Stop words, punctuation, numbers, non-alphabetic tokens, excluded entities/proper auxiliaries, and tokens below the minimum length should not become candidates. This is an inspection aid, not a replacement for unit assertions.

## 6. Backup and restore inspection

```powershell
python scripts/backup_db.py
```

Expected: a new timestamped file under `data/backups` and `Backup created and verified`. Open the backup read-only, run `PRAGMA integrity_check`, and confirm `users` and the Alembic revision match the source. The script refuses non-file SQLite URLs, missing sources, existing destinations, and source-equals-destination copies.

## 7. Complete gate

```powershell
python scripts/check_gate.py --phase P0
```

Expected final lines: `Gate P0: PASS` and the verification summary. Ruff lint, Ruff format, and pytest must all succeed. Static checks cover root layout, required files, source limits/hygiene, signatures/docstrings, layering, FSRS confinement, and frontend banned constructs. Caches belong under `data/cache`.

## 8. Container checks when Docker is available

```powershell
docker compose config
docker compose build
docker compose up -d
docker compose ps
Invoke-RestMethod http://127.0.0.1:8000/api/health
docker compose down
```

Confirm the container is healthy, runs as the non-root `lexidia` user, persists its named data volume across recreation, and is not published on a non-loopback host address. A successful local Python gate does not prove these container runtime checks; record Docker daemon/build limitations separately.

## 9. Optional legacy import on disposable targets only

The legacy tree is strictly read-only. Use a copied or newly migrated disposable target that already contains the exact later-phase `user_words` schema; P0's normal database intentionally lacks it. Run:

```powershell
python scripts/import_legacy_vocab.py D:\path\to\legacy.db --database-url sqlite:///D:/path/to/disposable-target.db
```

Run it twice and compare target rows. Expected: case-normalized source lemmas are deduplicated, duplicates are ignored, status is `learning`, source is `manual`, and no legacy file changes. The printed count is unique source rows attempted, not the number newly inserted. Never point this utility at a production database without a verified backup and the frozen target schema.
