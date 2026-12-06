# Manual QA

These checks supplement the automated P1b gate and subprocess smoke test. Commands run from the repository root in PowerShell. Automated verification must use `scripts/smoke_test.py`, which owns its server; only the explicitly interactive section below uses the development launcher.

## Executed P1b verification

The following checks were actually run on 2026-12-06 with Python 3.11.9 on Windows:

```powershell
python scripts/migrate.py
python scripts/check_gate.py --phase P1b
python scripts/smoke_test.py --phase P1b
```

Observed final gate result:

```text
Static gate: 0 violation(s)
All checks passed!
123 files already formatted
90 passed, 1 warning in 15.95s
Gate P1b: PASS
```

The warning is the visible upstream Starlette test-client deprecation warning; it is not filtered. Every JavaScript module also passed `node --check` with no output.

Observed smoke result:

```text
{"llm_provider": "mock", "spacy_model_loaded": true, "status": "ok", "version": "0.1.0"}
P1b old/new pages, chat persistence, marked stories, APIs, and future 404s verified
Smoke P1b: PASS
```

The bounded subprocess smoke run exercised `/`, all five pages, old/new assets, exact OpenAPI paths, dictionary/FSRS regression flows, chat list/create/message/detail and unknown-session 404, automatic and explicit story generation, marked targets and NLP results, selected-word data, and later-route 404s. It used a temporary database and free loopback port, terminated Uvicorn, and removed its temporary directory.

The real local migration reached `20261206_0003`; direct inspection confirmed 2,000 preserved definitions, empty new chat tables, and `integrity_check=ok`. Provider transport/error tests used `httpx.MockTransport`; no live external LLM or credential was used.

## Executed P1a verification

The following checks were actually run on 2026-12-06 with Python 3.11.9 on Windows:

```powershell
python scripts/build_starter_dictionary.py
python scripts/check_gate.py --phase P1a
python scripts/smoke_test.py --phase P1a
```

Observed starter output:

```text
Dictionary ready: raw_files=0 starter_inserted=0 total_definitions=2000
```

This was an idempotent rebuild against the already populated local database. Direct SQLite inspection returned 2,000 definitions, 2,000 distinct lemmas, 2,000 approximate-CEFR starter rows, FTS matches for `learning`, migration `20261206_0002`, and `integrity_check=ok`.

Observed gate result:

```text
Static gate: 0 violation(s)
All checks passed!
95 files already formatted
52 passed, 1 warning in 10.74s
Gate P1a: PASS
```

The warning is the visible upstream Starlette test-client deprecation warning; it is not filtered. All JavaScript modules also passed `node --check`. Node was used only as a syntax checker, not as a frontend dependency or bundler.

Observed smoke result:

```text
{"llm_provider": "mock", "spacy_model_loaded": true, "status": "ok", "version": "0.1.0"}
P1a pages, static assets, FTS lookup, vocabulary lifecycle, and FSRS review verified
Smoke P1a: PASS
```

The smoke run exercised `/`, Dictionary/Review/Words HTML, static assets, exact OpenAPI paths, FTS search, `apples` -> `apple` lookup, phrase lookup, idempotent word creation, filtered listing, four real FSRS previews, a Good review, status/ignore/remove operations, cascaded counters, and 404s for dev-only/future routes. It used a temporary database and free loopback port, terminated Uvicorn, and removed its temporary directory.

## 1. Clean setup and migration

1. Create `.venv`, install `requirements-dev.txt`, copy `.env.example` to `.env`, and retain `LLM_PROVIDER=mock`.
2. Run `python scripts/setup_nlp_data.py` twice. Expect spaCy `en_core_web_md`, WordNet, and cmudict verification with no unnecessary second model installation.
3. Use a disposable `DATABASE_URL` and run `python scripts/migrate.py` twice. Expect head `20261206_0003` and no duplicate migration effects.
4. Inspect application connection pragmas: foreign keys `1`, busy timeout `30000`, journal mode `wal`, synchronous mode `NORMAL`.
5. Run the starter builder twice. Expect real definitions on the first empty build and `starter_inserted=0` on the repeat. Never treat generated database files as commit content.

## 2. Import checks on copies or disposable databases

Use small known fixtures before large third-party datasets:

```powershell
python scripts/import_dictionary.py tests\fixtures\dictionary\oxford.csv --format oxford
python scripts/import_dictionary.py tests\fixtures\dictionary\kaikki.jsonl --format kaikki
python scripts/import_dictionary.py tests\fixtures\dictionary\generic.csv --format generic
python scripts/import_dictionary.py tests\fixtures\dictionary\opted.csv --format opted
python scripts/enrich_cefr.py tests\fixtures\dictionary\cefr.csv
python scripts/enrich_ipa.py tests\fixtures\dictionary\ipa.csv
```

Run each definition import twice and compare row counts. Expected: trimming, source detection, malformed-row handling, deduplication, real Zipf values, and working FTS search. Gzip behavior is covered by automated tests. Confirm CEFR/IPA enrichment changes only existing matching rows and remains idempotent. Back up any valued database first.

## 3. Interactive browser checklist — not exercised in this phase run

No built-in browser automation tool was available in the implementation session. Server-rendered HTML, module integrity, JavaScript syntax, APIs, and static interaction contracts were verified, but the following visual/browser behaviors remain **unverified** until a person or browser runner performs them.

Start `python scripts/run_dev.py --no-reload` interactively and open `http://127.0.0.1:8000/dictionary`.

### Shell and theme

- Confirm the 248px sidebar, centered content, mock-provider badge, and live Review due badge.
- Toggle light/dark mode, reload, and confirm the selected theme is restored without a light/dark flash.
- Resize to 799px and then 360px. Confirm the top bar/menu appears, the backdrop and Escape close navigation, focus is visible, and no horizontal page overflow occurs.
- Navigate with Tab/Shift+Tab and activate controls with Enter/Space. Confirm accessible names on icon buttons.
- Enable reduced motion at OS/browser level and confirm animations are effectively disabled.

### Dictionary and capture

- Type a prefix and confirm debounced loading/results, exact/prefix ranking, and an honest empty state.
- Disconnect or otherwise force a request failure and confirm the error state and Retry control.
- Open a result; inspect POS, IPA, CEFR/`Approx.` label, definitions, examples, and collocations.
- Add the word, confirm the button changes to In deck and the Review due count updates. Repeat lookup and confirm no duplicate is created.
- Double-click a word inside a definition and confirm recursive lookup. Select a two-to-three-word phrase and confirm the floating Look up chip and saved context.
- Test a missing word; confirm no definition is fabricated. Close the dialog with its button, backdrop, and Escape.

### Review

- Add a fresh learning word, open Review, and confirm its context hides the target before reveal.
- Press Space; confirm definition/metadata and all four interval buttons appear.
- Press keys 1, 2, 3, and 4 on separate suitable cards; confirm exactly one request per key, progress updates, and the next card/empty state appears.
- Confirm known, ignored, and future cards do not appear. Exhaust the configured new-card allowance and confirm previously reviewed due cards still appear while unseen cards are throttled.
- Force a review failure and confirm controls recover with a visible toast rather than silently dropping the card.

### Words and styleguide

- Filter by text and each status; page through enough seeded words and verify Previous/Next boundaries.
- Change status with the select, use Ignore, and confirm due-queue changes. Remove a disposable word and confirm its row and review history disappear.
- Confirm `/dev/styleguide` is 404 with `ENV=test` and renders every component with `ENV=dev`; exercise its dialog and toast.
- Confirm Chat and Stories navigate to implemented pages and no calibration/media/suggestion/character links are visible.

### Chat

- Create several sessions, reload, and confirm newest-first summaries, message counts, selected state, complete thread, and first-message-derived title.
- Send with Enter, insert a newline with Shift+Enter, and confirm IME composition does not send. Check the auto-growing bounded textarea, typing indicator, and disabled duplicate submission.
- Force a provider failure; confirm a visible error and Retry, retained composer text, and no partial exchange. Retry successfully and confirm exactly one persisted user/assistant pair.
- Verify long conversations still load completely. Double-click/select text in a message, add it, and confirm the saved source is `chat`, source reference is the message ID, and context contains only the message sentence rather than the role label.
- Inspect rendered `**marked**` text and try markup-like input; confirm only escaped marked rendering is possible.

### Stories

- Generate with an empty learning deck and confirm honest validation feedback. Add learning words, generate automatically, and confirm due/low-mastery selection, requested genre/count, loading state, and selected-word details.
- Choose explicit picker IDs in a deliberate order and confirm the response uses only those owned learning words. Try unknown/known/ignored IDs through the API and confirm 422 responses.
- Confirm marked output is capture-able, found/missing chips match the returned prose, and `attempts=2` is shown after correction without hiding unresolved targets.
- Double-click/select output text, add it, and confirm source `story`, sentence context, and optional source reference behavior. Force provider/JSON failure and confirm Retry does not fabricate a story.

Stop the interactive server with Ctrl+C when finished.

## 4. Backup and container checks

```powershell
python scripts/backup_db.py
docker compose config
```

Backups use SQLite's online backup API and integrity-check the result. Container build/runtime, non-root execution, healthcheck, and volume persistence still require an available Docker Linux daemon and were not verified on this host. Legacy source `D:\progs\IDE\MainProjs\NLP\textAnalytics` remains strictly read-only.
