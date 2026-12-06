# Build Progress

Authoritative specification: `docs/BUILD_SPEC.md`.

## Current state

- Active phase: P0, implemented and verified; awaiting parent-agent acceptance before any later phase.
- Completed phases: P0.
- P1a has not been started.
- Workspace started empty on 2026-12-06.
- Local Python: 3.11.9 at `C:\Users\FGstore\AppData\Local\Programs\Python\Python311\python.exe`; `.venv` uses the same version.
- Docker CLI: 28.4.0. `docker compose config` passes. The Docker Linux daemon is unavailable (`DockerDesktopLinuxEngine` named pipe not found), so image build/runtime remain unverified.
- Legacy source `D:\progs\IDE\MainProjs\NLP\textAnalytics` remains strictly read-only.

## Phase log

### P0 — 2026-12-06

Implemented and documented the complete P0 foundation. The only application table is `users`; the only application API path is `/api/health`. No P1a model, route, design system, dictionary, deck, FSRS review behavior, or other later-phase feature was introduced.

Verification results:

- `python scripts/setup_nlp_data.py`: PASS, including an idempotent repeat. `en_core_web_md` 3.8.0 loads with 300-dimensional vectors; WordNet returns 8 synsets for `learning`; cmudict has 126,052 entries and a verified pronunciation for `learning`.
- `python scripts/migrate.py`: PASS, database upgraded to head `20261206_0001`.
- `python scripts/backup_db.py`: PASS, timestamped backup created and integrity-checked.
- `python scripts/check_gate.py --phase P0`: PASS, 0 static violations; Ruff lint passed; 61 files formatted; 26 tests passed with one visible upstream Starlette deprecation warning in 5.75 seconds.
- `python scripts/smoke_test.py --phase P0`: PASS using a real subprocess Uvicorn server on a free loopback port. Health, OpenAPI, docs, and future-route 404 behavior passed; spaCy was loaded and the provider was `mock`. Child termination and temporary-file cleanup completed.
- Dependency verification: PASS; all 18 direct pins match installed versions and `pip check` reports no broken requirements.
- `python scripts/run_dev.py --help`: PASS through system-Python-to-`.venv` bootstrap, without starting a server.
- `docker compose config`: PASS with host loopback publication and named data volume.

Legacy audit:

- `docs/LEGACY_AUDIT.md` covers 20,782 files and 691,031,976 bytes with zero inspection errors.
- The audit has 20,843 lines and is 7,225,903 bytes.
- All files were read and SHA-256 hashed. Seventeen first-party SQLite databases were opened and integrity-checked; three PDFs received structural metadata inspection.
- No legacy source was edited. The post-audit Git status had modified/untracked entries but there was no initial baseline, so their origin is not asserted. See `docs/DECISIONS.md` and `docs/reports/P0.md`.

Deviations and limitations:

- `.venv` is the explicitly requested, documented, Git-ignored local root-layout exception. No other root check was weakened.
- The digital-wordlist PDF has no directly detectable page objects under the structural parser; this is reported as a parser limitation.
- Docker image build/runtime, non-root execution, healthcheck, and volume persistence could not be tested without a daemon.
- CI targets Python 3.12/Ubuntu but has not run remotely; local verification is Python 3.11.9/Windows.
- The upstream Starlette test-client deprecation warning is visible and not filtered.

Full evidence and file inventory: `docs/reports/P0.md`.
