# Data model

## P0 scope

The application owns exactly one business table, `users`, plus Alembic's `alembic_version` bookkeeping table. There are no dictionary, deck, card, review, import, chat, or settings tables in this phase. The optional legacy-import script does not create a later-phase table: it requires an explicitly supplied target database that already has the frozen `user_words` schema.

## `users`

Defined by `backend/app/models/user.py` and migration `20261206_0001_create_users`.

| Column | SQL type | Constraints | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | Primary key | Local user identifier. The bootstrap creates ID `1`. |
| `username` | VARCHAR(80) | NOT NULL, UNIQUE | Display/account name; default `local`. |
| `created_at` | DATETIME | NOT NULL | Creation timestamp stored as naive UTC. |

There are no authentication, password, CEFR, calibration, or profile fields in P0.

Application startup calls `ensure_default_user()` inside an immediate write transaction. The operation is idempotent and creates only the default row when it is absent.

## Time representation

`UTCDateTime` is a SQLAlchemy `TypeDecorator` over `DateTime`:

- Aware input is converted to UTC and stripped of timezone information before SQLite storage.
- Naive input is interpreted as already-UTC and stored unchanged.
- Naive values read from SQLite are returned with `timezone.utc` attached.
- Aware values returned by another backend are normalized to UTC.

SQLite has no native timezone-aware datetime type; this convention prevents ambiguous database values while preserving aware datetimes at the application boundary.

## SQLite connection behavior

Every SQLite connection receives:

```sql
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;
PRAGMA synchronous=NORMAL;
PRAGMA busy_timeout=30000;
```

Engines use `check_same_thread=false` and `pool_pre_ping=true`. SQLAlchemy sessions are synchronous and request-scoped. `write_transaction()` issues `BEGIN IMMEDIATE`; lock acquisition allows the initial attempt plus three retries with exponential backoff and jitter. The context manager commits on success and rolls back on every exception.

## Migrations

Alembic uses the actual declarative metadata and `render_as_batch=True` in both online and offline modes, preserving SQLite compatibility for later table alterations.

```powershell
python scripts/migrate.py
python scripts/migrate.py --database-url sqlite:///D:/absolute/path/test.db --revision head
```

The migration script records `20261206_0001` as the current head. Tests verify both a fresh upgrade and an idempotent second upgrade.

## Files and backups

Default database: `data/db/lexidia.db`. Runtime state is not committed. `scripts/backup_db.py` opens the source read-only, uses `sqlite3.Connection.backup()`, refuses to overwrite a file or copy onto the source, and runs `PRAGMA integrity_check` on the result. Timestamped backups default to `data/backups`.

## NLP data is not relational state

The spaCy model is installed in the virtual environment. WordNet is stored in `data/cache/nltk_data`, and cmudict uses its packaged pronunciation data. Vocabulary analysis returns immutable in-memory dataclasses and has no database dependency.
