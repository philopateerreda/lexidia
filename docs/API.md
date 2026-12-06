# API

## Scope and conventions

P1a exposes health, dictionary, learner vocabulary, and review APIs. The default base URL is `http://127.0.0.1:8000`. Handlers are synchronous, routes perform validation and one service call, and responses use typed Pydantic schemas.

There is no authentication: this is an unauthenticated local, single-user application and every learner operation uses local user ID `1`. Keep the server bound to loopback. Chat, story, calibration, media, suggestion, and other later-phase routes are not present.

FastAPI also serves `GET /openapi.json`, `GET /docs`, and `GET /redoc`. The P1a OpenAPI `paths` object contains exactly the ten application paths documented below.

## Health

### `GET /api/health`

Returns process and NLP readiness without contacting an external service.

```json
{
  "status": "ok",
  "version": "0.1.0",
  "llm_provider": "mock",
  "spacy_model_loaded": true
}
```

`spacy_model_loaded` can be `false` before first use only when `NLP_LAZY_LOAD=true`.

## Dictionary

### `GET /api/dictionary/search?q={query}`

Searches headword, definition, example, and collocation text using external-content FTS5. Alphanumeric query tokens become bounded prefix expressions; exact and prefix headwords rank first, followed by CEFR band, descending Zipf frequency, and `bm25`. At most 30 definitions are returned.

- `q`: required, 1–100 characters.
- Response: `200 OK` with `query` and `results`.

Each result contains `id`, `headword`, `pos`, `definition`, `ipa`, `cefr_level`, `cefr_is_approximate`, `zipf_score`, `example_sentence`, `collocations`, and `source`. Starter entries have source `wordnet-starter-cefr-approximate` and `cefr_is_approximate=true`; the UI labels those levels `Approx.`.

### `GET /api/dictionary/lookup?word={text}`

Resolves one word through spaCy lemmatization, or a two-to-three-word phrase through phrase normalization. If the normalized form has no dictionary row, the lowercase surface form is tried. More than three tokens or blank input is rejected.

Response fields:

| Field | Meaning |
| --- | --- |
| `query`, `lemma` | Original input and resolved dictionary/deck lemma. |
| `found` | Whether at least one definition matched. |
| `definitions` | Definition objects in the same shape as search results. |
| `in_deck`, `user_word_id`, `status` | Current vocabulary-spine membership and lifecycle state. |
| `is_target` | Frozen target flag; target behavior belongs to a later phase. |
| `due` | Current learning due timestamp, or `null`. |

Lookup returns `found=false` with empty definitions rather than inventing text. A word absent from the dictionary can still be added manually.

## Learner vocabulary

### `GET /api/words`

Lists owned words in stable due/lemma order.

Query parameters:

- `q`: optional case-insensitive lemma substring, maximum 100 characters.
- `status`: optional `learning`, `known`, or `ignored`.
- `page`: integer greater than or equal to 1; default 1.
- `page_size`: 1–100; default 25.

Response: `items`, `total`, `page`, `page_size`, and computed `pages`. Each item includes the spine fields, scheduling metadata, and its primary dictionary `definition`, `cefr_level`, and `ipa`.

### `POST /api/words`

Creates a learning word with a real serialized FSRS card due immediately. The lemma is normalized through the same lookup logic and is unique per user.

```json
{
  "lemma": "apple",
  "dictionary_entry_id": 42,
  "pos": "noun",
  "source": "manual",
  "source_ref_id": null,
  "context_sentence": "She ate an apple after class."
}
```

Only `lemma` is required. `dictionary_entry_id`, `pos`, `source_ref_id`, and `context_sentence` are optional. Accepted source values are `chat`, `story`, `calibration`, `srt`, and `manual`; P1a itself creates manual entries.

Response: `201 Created` with `word` and `created`. Repeating an existing normalized lemma is idempotent: it returns the existing word with `created=false` and does not reset its schedule. An unknown dictionary ID returns 404.

### `PUT /api/words/{word_id}/status`

Body: `{"status":"learning"}`, `known`, or `ignored`. Returns the updated word. Moving out of learning removes it from due queues; restoring learning restores its serialized FSRS due date (or initializes a card if none exists).

### `POST /api/words/{word_id}/ignore`

Convenience operation equivalent to setting `status=ignored`. Returns the updated word.

### `DELETE /api/words/{word_id}`

Permanently deletes the owned word and cascades its review logs. Response: `204 No Content`. Missing or unowned IDs return 404.

## Review and scheduling

### `GET /api/review/due`

Returns due `learning` cards ordered by due date and ID, with up to 50 loaded items and `total_available`. Known, ignored, and future cards are excluded.

Each item contains `user_word_id`, lemma/POS/definition/example/context/CEFR/IPA, `due`, and `intervals`. The interval map has exactly `again`, `hard`, `good`, and `easy`; each value is obtained by scheduling an isolated copy through the installed `fsrs` library.

New-card throttling applies only to cards with no previous review. A card counts as new on the UTC day of its **first** review, regardless of its creation date. Previously reviewed cards remain available when the new-card allowance is exhausted.

### `POST /api/review/{word_id}`

Body: `{"rating":1}` through `{"rating":4}`:

| Rating | Meaning |
| --- | --- |
| 1 | Again |
| 2 | Hard |
| 3 | Good |
| 4 | Easy |

The service calls `Scheduler.review_card`, serializes the returned card with `Card.to_json()`, updates denormalized due/state/last-review fields, and inserts a review log. Response: updated `word` and `stats`. A future, non-learning, unknown, or over-limit card returns the appropriate 404/409/422 error; no schedule is fabricated.

### `GET /api/review/stats`

Returns:

- `total`, `learning`, `known`, `ignored`
- `due`: all currently due learning rows, including cards beyond the new-card queue allowance
- `reviewed_today`: review events since UTC midnight
- `new_reviewed_today`: distinct cards whose first review occurred since UTC midnight
- `daily_new_limit`, `new_remaining`

`DAILY_NEW_CARD_LIMIT` defaults to 20 and is configurable through Settings.

## Server-rendered pages

These routes are excluded from OpenAPI:

| Route | Behavior |
| --- | --- |
| `GET /` | `307` redirect to `/dictionary`. |
| `GET /dictionary` | Live search and shared word modal. |
| `GET /review` | Cloze review, Space reveal, 1–4 rating, intervals and progress. |
| `GET /words` | Search/filter/paginate and lifecycle controls. |
| `GET /dev/styleguide` | Design-system reference only when `ENV=dev`; otherwise 404. |

Static assets are served below `/static/` and HTML references include `?v=0.1.0`.

## Errors

Domain, request-validation, and HTTP exceptions use one safe envelope:

```json
{
  "error": {
    "code": "not_found",
    "message": "Resource not found."
  }
}
```

Stable domain codes are `application_error` (400), `not_found` (404), `validation_failed` (422), `conflict` (409), and `external_service_error` (503). Request parsing/validation failures use `validation_failed` (422). Unmatched routes use `http_error`. Credentials and internal secrets are never included.

Example local calls:

```powershell
Invoke-RestMethod 'http://127.0.0.1:8000/api/dictionary/search?q=learn'
Invoke-RestMethod 'http://127.0.0.1:8000/api/dictionary/lookup?word=learning'
Invoke-RestMethod 'http://127.0.0.1:8000/api/review/due'
```
