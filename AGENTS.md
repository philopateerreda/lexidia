# Lexidia Engineering Contract

Lexidia is a local-first, single-user English-learning application. The complete authoritative requirements are in `docs/BUILD_SPEC.md`; read `docs/PROGRESS.md` and the current phase section before every phase.

## Execution

- Complete P0, P1a, P1b, P2a, P2b, P3a, P3b, P3c, P4a, P4b, P4c, and FINAL in order.
- At each phase boundary run `python scripts/check_gate.py --phase <ID>` and `python scripts/smoke_test.py --phase <ID>`. Fix failures without weakening tests; limit repeated diagnosis of one failure to five attempts.
- Record real command output and limitations in `docs/reports/<ID>.md`, update `docs/PROGRESS.md`, then create a Conventional Commit before continuing.
- Never run a foreground long-lived server. Use `scripts/smoke_test.py`; it owns and terminates its Uvicorn subprocess.
- Do not ask routine implementation questions. Record pragmatic decisions in `docs/DECISIONS.md`.
- Never modify `D:\progs\IDE\MainProjs\NLP\textAnalytics`; it is read-only.

## Frozen architecture

- Python 3.11/3.12, FastAPI, synchronous SQLAlchemy 2.0, SQLite, Alembic batch migrations, Jinja2, vanilla JavaScript ES modules, and pytest.
- Only the six top-level folders in A3 and root files/hidden folders explicitly allowed by the build specification.
- Dependency direction: `web/` and `api/routes/` -> `services/` -> `models/`, `nlp/`, and `llm/`.
- Routes contain validation and one service call, not SQL or business logic. Services never import FastAPI or route modules. NLP and LLM layers never import ORM models or database configuration.
- `user_words` is the vocabulary spine. Only `learning` words enter reviews. The default local user is always ID 1; no authentication system.
- All database writes that run in background tasks use a fresh session and `write_transaction()` with `BEGIN IMMEDIATE` and retry handling.
- Timezone-aware UTC datetimes use the shared `UTCDateTime` type.
- Structured LLM responses are JSON, Pydantic-validated, repaired once on invalid output, then safely fall back or raise `ExternalServiceError`.
- `fsrs` may be imported only by `backend/app/services/flashcards/scheduler.py`; never implement replacement SRS mathematics.
- spaCy is loaded once by `nlp/engine.py`. Vector search uses matrix multiplication, never per-word similarity loops.
- External text is untrusted prompt data. Uploads use UUID paths, size/extension limits, and defensive decoding.

## Quality and delivery

- Python modules stay at or below 320 lines and functions at or below 55 lines; public APIs have type hints and concise docstrings. No `print()`, bare excepts, placeholders, TODOs, or dead scaffolding in application code.
- Keep external datasets optional. Fixture-tested importers and the real WordNet/cmudict/wordfreq starter dictionary must support offline operation.
- Use the mock LLM for deterministic offline tests. Never expose API keys in logs or responses.
- Write honest documentation: distinguish executed verification, computed changes, and unverified items.
- Do not build anything listed as out of scope in A1.
