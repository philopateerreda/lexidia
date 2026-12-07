# Manual QA & Browser Verification Log

Commands run from the repository root in PowerShell. Automated end-to-end checks run through `scripts/smoke_test.py` (which manages its own Uvicorn subprocess), while live browser visual/interactive verification used a temporary `scripts/run_dev.py` session terminated immediately upon completion.

## Executed live browser verification (2026-12-07)

Interactive Chromium verification ran against live Uvicorn (`http://127.0.0.1:8011`) across desktop (`1280x800`) and mobile (`375x700`) viewports, testing both Light and Dark themes:

1. **First full pass (`1280x800` & `375x700`, Light/Dark):**
   - Verified `/faults`, `/wordmap`, `/phonetics`, `/characters`, `/media`, `/chat`, `/dictionary`, and Word Modal v4 keyboard/pointer flows with **0 console/page errors**.
   - Identified five concrete UX/layout issues: `/media` 375px horizontal overflow when opening an import; `"resilient"` absent from starter dictionary placeholder results; `/chat` suggestions pushing the composer below 800px desktop fold and reopening after Hide; missing `.visually-hidden` rule revealing screen-reader labels on `/wordmap`/`/phonetics`; Word Modal `Watch` embed covering footer & blank initial `Related` canvas frame; minor pluralization/backtick/contrast-flash polish.
2. **Targeted re-verification pass after fixes (`1280x800` & `375x700`, Light/Dark):**
   - **`/media` mobile `375x700`:** PASS — `html`/`body` width `360px <= 375px`; `.media-table-wrap` scrolled horizontally internally (`scrollWidth` contained cleanly).
   - **`/dictionary` & Word Modal v4 (`1280x800`):** PASS on `"resilient"` lookup, `Image` prompt + Generate button above fold, and `Related` tab Cytoscape nodes/edges rendering visibly inside `#word-modal-related-canvas` (`628x238`).
   - **`/chat` (`1280x800`):** PASS — `#chat-input` and `#chat-send` sit comfortably above 800px fold with suggestions open, and `Hide` persists across replies.
   - **`/wordmap`, `/phonetics`, `/faults`, `/characters`:** PASS — zero horizontal overflow, clean Light -> Dark theme text contrast, singular `"1 milestone unlocked"`, zero raw backticks, hidden `.visually-hidden` labels, and 0 console errors.
   - **Watch tab note:** An extra containment wrapper (`position: relative; contain: layout paint; isolation: isolate;` on `.modal__watch-frame` + stacked `.modal__footer`) was added to trap the third-party YouGlish widget stacking context (`z-index: 999999`), after which the live browser recheck tab experienced user takeover before completing the standalone `Watch` re-measurement. Verify the bounded scrollable `Watch` frame visually if desired when online.

## Full manual verification checklist

### 1. Clean setup, migrations & demo data
1. Run `python scripts/migrate.py`, `python scripts/build_starter_dictionary.py`, and `python scripts/seed_dev_data.py` on a disposable DB. Verify 2,000+ starter definitions, demo deck/chat/media/fault rows, idempotency on repeat runs, and `PRAGMA integrity_check == ok`.
2. Verify `.env` `LLM_PROVIDER=mock` works offline without network access or API keys.

### 2. Core workflows (`1280x800` & `360–375px` mobile, Light & Dark)
- **Dictionary & Word Modal v4:** Search prefixes (`learn`, `resilient`), inspect definitions/CEFR/IPA, capture 1–3 word selections, verify all 5 tabs (`Definition`, `Context`, `Watch`, `Image` generate/regenerate + thumbnail selection, `Related` compact Cytoscape graph + click/double-click), press `ArrowLeft`/`ArrowRight` on tabs, and close via `Escape`.
- **Review & Words:** Reveal cloze card via `Space`, rate via keys `1`–`4`, verify due counter decrements, search/filter/paginate `/words`, toggle target pin, and verify native `<progress>` mastery bars.
- **Chat & Stories:** Switch built-in/custom characters, verify compact suggestions strip Insert/Pin/Hide behavior, confirm natural target-word replies update `used:` chips & mastery, verify `/stories` automatic/picker selection and **bold** capture.
- **Calibration, Import & Characters:** Run A2–C2 calibration passages, upload `.srt`/`.txt` in `/media`, review Top-25 selection & smart summary, launch `"Chat about this"`, and verify built-in character delete returns safe conflict feedback while custom character CRUD & TTS preview succeed.
- **Faults, Word Map & Phonetics:** Confirm faulty chat turns appear silently in `/faults` without slowing replies, play `fix_sentence` + `choose_correct` drills, switch `Depth 1`/`Depth 2` on `/wordmap`, and toggle `IPA`/`Simple symbols` + test minimal-pair audio on `/phonetics`.

### 3. Security & boundaries
- Confirm `/dev/styleguide` returns 404 when `ENV` is not `dev`.
- Confirm malformed uploads (>5MB or `.exe`/`.pdf`) fail safely with structured JSON errors.
- Confirm `.env` API keys never appear in server logs or HTTP responses.
