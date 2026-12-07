# API

## P3b additions

- `POST /api/media/{media_id}/summarize`: condenses transcript evenly within `MEDIA_SUMMARY_WORD_BUDGET` and saves smart-tier `{synopsis, themes, tone, key_characters}`.
- `GET /api/characters`: lists seeded built-in and custom learner characters.
- `POST /api/characters`, `PUT /api/characters/{character_id}`, `DELETE /api/characters/{character_id}`: custom persona CRUD (`409` on built-ins).
- `POST /api/chat/sessions`: now accepts `mode: "free" | "media"`, `character_id`, and `media_source_id`.
- `PUT /api/chat/sessions/{session_id}/character`: updates session character persona.
- Page route `GET /characters`: renders the Characters studio and voice picker.

## P3a additions

- `POST /api/media`: multipart upload (`.srt` or `.txt` within `MAX_UPLOAD_MB`), stores under UUID path, extracts top 30 Krashen *i+1* words.
- `GET /api/media`: lists owned imports newest-first.
- `GET /api/media/{media_id}`: returns source details and scored words with live `in_deck` flags.
- `POST /api/media/{media_id}/add-words`: saves selected words with `source="srt"`, `source_ref_id=media_id`, and context sentence.
- `DELETE /api/media/{media_id}`: cascades database rows and deletes stored upload file.
- Page route `GET /media`: renders the Import UI.

## P2b additions

- `GET /api/chat/sessions/{session_id}/suggestions`: returns 3–5 suggested deck words (`source`: `llm | fallback | empty`) with short contextual hints.
- `POST /api/words/{lemma}/contrast`: optional `{compare_with}`, contrasts register, tone, collocations, and example sentences against WordNet synonyms or chosen comparison word.
- `POST /api/words/{lemma}/scene`: generates a sensory mental scene, visualization prompts, and anchor sentence.

## P2a additions

- `GET /api/calibration/status`: returns stored `cefr_estimate`, `is_approximate=true`, `label`, `calibrated_at`, and disclaimer `note`.
- `POST /api/calibration/sessions`: creates a `calibration` session and returns 3 pre-tokenized A2–C2 passages.
- `POST /api/calibration/{session_id}/submit`: records tapped `unknown_words` as `learning` (`source=calibration`), unmarked content lemmas as `known`, computes an approximate CEFR estimate, and updates `users`.
- `PUT /api/words/{word_id}/target`: pins/unpins `is_target` on `learning` words up to `TARGET_WORD_LIMIT` (default 20). `GET /api/words` also supports `?is_target=true`.
- `POST /api/chat/sessions/{session_id}/messages`: applies `apply_chat_usage_tracking` (meta-question guard for `< 4` words or definitional prompts; updates `mastery_weight`, `last_used_at`, `user_message.meta.used_targets`, and cooldown-gated implicit `Good` FSRS review logged as `kind=implicit_chat`).
- Page route `GET /calibration` renders the interactive calibration screen.

## Scope and conventions

P1b exposes health, dictionary, learner vocabulary, review, chat, and story APIs. The default base URL is `http://127.0.0.1:8000`. Handlers are synchronous, routes perform validation and one service call, and responses use typed Pydantic schemas.

There is no authentication: this is an unauthenticated local, single-user application and every learner operation uses local user ID `1`. Keep the server bound to loopback. Calibration, media, suggestions, characters, and other later-phase routes are not present.

FastAPI also serves `GET /openapi.json`, `GET /docs`, and `GET /redoc`. The P1b OpenAPI `paths` object contains exactly the fourteen application paths documented below.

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

Only `lemma` is required. `dictionary_entry_id`, `pos`, `source_ref_id`, and `context_sentence` are optional. Accepted source values are `chat`, `story`, `calibration`, `srt`, and `manual`; manual additions and P1b chat/story word capture use their corresponding provenance values.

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

## Chat

P1b implements free chat only. The default provider is the deterministic offline mock; `LLM_PROVIDER=openai_compatible` selects the synchronous OpenAI-compatible client configured by `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_FAST_MODEL`, `LLM_SMART_MODEL`, `LLM_TIMEOUT_SECONDS`, and `LLM_MAX_TOKENS`. Both model tiers default to `LLM_MODEL` when unset.

### `POST /api/chat/sessions`

Creates an owned empty conversation. Body:

```json
{
  "title": "Practice",
  "mode": "free"
}
```

Both fields are optional; the title defaults to `New conversation` and only `mode=free` is accepted. Response: `201 Created` with session `id`, `title`, `mode`, `created_at`, `message_count=0`, and an empty `messages` list.

### `GET /api/chat/sessions`

Returns `items`, newest first. Every summary includes `message_count`; no message bodies are included in this list.

### `GET /api/chat/sessions/{session_id}`

Returns one owned session with its complete chronological persisted `messages`. Each message contains `id`, `session_id`, `role` (`user` or `assistant`), `content`, JSON `meta`, and `created_at`. Missing or unowned sessions return 404.

### `POST /api/chat/sessions/{session_id}/messages`

Body: `{"content":"How can I practice this word?"}`. Content is trimmed and must contain 1–8,000 visible characters. The prompt builder retains the system instruction and latest configured history (`CHAT_HISTORY_MESSAGES=20` by default), while delimiting learner-controlled current and historical text as untrusted. The database retains the complete conversation even when outbound history is capped.

The fast-tier provider is called before the SQLite write transaction. On success, the user and assistant messages are persisted atomically and returned as `session`, `user_message`, and `assistant_message`. Assistant metadata records `task`, `tier`, `provider`, and `model`. The first exchange replaces an untouched `New conversation` title with up to 80 characters of the learner message. Provider failures return a sanitized 503 and persist neither half of the exchange.

## Stories

### `POST /api/stories`

Generates one marked story from the learner's vocabulary spine:

```json
{
  "genre": "mystery",
  "word_count": 8,
  "word_ids": [12, 7]
}
```

`genre` is required, trimmed, nonblank, and at most 60 characters. `word_count` defaults to 8 and accepts 1–30. If nonempty `word_ids` is supplied, those owned **learning** words are used in request order with duplicates removed; invalid, unknown, known, or ignored selections are rejected. Otherwise the service selects due and then low-mastery learning words. An empty learning deck returns 422.

The smart-tier provider must return Pydantic-validated JSON containing `story` and mark targets as `**word**`. Malformed or schema-invalid JSON receives exactly one JSON repair request. spaCy lemmas and one-to-three-token n-grams validate actual target occurrences; if any are absent, one story-correction request is issued and the final text is validated again.

Response fields are `story`, `genre`, `words` (selected typed word objects), `found`, `missing`, and `attempts` (1 or 2). `found` and `missing` describe the returned story, not merely the requested prompt, so unresolved targets are reported honestly. Provider/structured-output failures return a sanitized 503.

## Calibration, tracking & chat insights (P2a–P2b)

- `GET /api/calibration/status`: Returns current `users.cefr_estimate` (labeled approximate), `calibrated_at`, and passage count.
- `POST /api/calibration/sessions`: Creates a calibration session (`chat_sessions(mode='calibration')`) and returns three A2–C2 tokenized passages (`data/seeds/calibration_passages.json`).
- `POST /api/calibration/{session_id}/submit`: Saves unknown tokens to deck (preserving existing `learning` schedules cleanly), computes approximate CEFR estimate, and sets `users.cefr_estimate`.
- `PUT /api/words/{word_id}/target`: Pins/unpins a learning word up to `TARGET_WORD_LIMIT` (`20`).
- `GET /api/chat/sessions/{session_id}/suggestions`: Builds a deterministic 10-word pool from pinned targets, due/low-mastery cards, and dictionary neighbors; invokes fast-tier LLM (`fallback` cleanly on error) to pick 3–5 suggestions with contextual hints.
- `POST /api/words/{lemma}/contrast`: Smart-tier synonym nuance comparison grounded in WordNet synonyms and stored collocations (`compare_with` optional).
- `POST /api/words/{lemma}/scene`: Smart-tier sensory mental scene + anchor sentence for memory recall.

## Media imports, summarization & characters (P3a–P3b)

- `POST /api/media`: Streaming upload of `.srt`/`.txt` up to `MAX_UPLOAD_MB`, subtitle/speaker/cue stripping, Krashen *i+1* ranking, returning source summary and top 30 words.
- `GET /api/media` / `GET /api/media/{media_id}` / `DELETE /api/media/{media_id}`: List, inspect, and clean up uploaded files + word rows.
- `POST /api/media/{media_id}/add-words`: Idempotently adds checked extracted candidates (`source="srt"`) with saved context sentences.
- `POST /api/media/{media_id}/summarize`: Condenses spaced transcript chunks within `MEDIA_SUMMARY_WORD_BUDGET` into smart-tier JSON `synopsis`, `themes`, `tone`, and `key_characters`.
- `GET /api/characters`, `POST /api/characters`, `PUT /api/characters/{character_id}`, `DELETE /api/characters/{character_id}`: Lists 3 protected built-in personas + custom learner character CRUD (returns `409 Conflict` when attempting to modify/delete built-ins).
- `PUT /api/chat/sessions/{session_id}/character`: Updates or clears the character attached to an owned chat session (also supports `mode="media"` + `media_source_id` on `POST /api/chat/sessions`).

## Word illustrations (P3c)

- `GET /api/words/{lemma}/images`: Returns `lemma`, `default_prompt`, `chosen_image_id`, active `provider`, and cached `items`.
- `POST /api/words/{lemma}/images`: Accepts optional `{ "prompt": "..." }`, reuses cached files matching `(lemma, sha256(prompt))`, or invokes `ImageProvider`, stores UUID file under `data/cache/images/`, and assigns `chosen_image_id` if in the deck.
- `PUT /api/words/{lemma}/images/{image_id}/select`: Sets `user_words.chosen_image_id` for a saved deck word.
- `GET /api/images/{image_id}/file`: Serves cached SVG/PNG bytes cleanly by image ID.

## Fault analytics & drills (P4a)

- `GET /api/faults/summary`: Returns recurring category occurrence/streak counters, recent error logs, and unlocked milestones.
- `GET /api/faults/drills`: Builds `fix_sentence` and `choose_correct` drills from stored `error_logs` (optional `category`, `mode`, `limit`).
- `POST /api/faults/drills/{error_id}/answer`: Grades normalized answers (plus optional fast-tier judge for `fix_sentence`) and returns expected correction and explanation.

## Vector-backed Word Map (P4b)

- `GET /api/wordmap/{lemma}`: Accepts optional `depth` (`1` or `2`, default `1`) and `max_nodes` (`2..60`, default `60`). Returns `{center, depth, max_nodes, nodes, edges}` merging WordNet links, stored context/chat co-occurrence, and normalized `float32` vector similarity with live deck status and mastery.

## Phonetics & pronunciation (P4c)

- `GET /api/phonetics/chart`: Returns grouped vowels/diphthongs and consonants in IPA and simplified notation plus explicit Web Speech TTS and out-of-scope scoring notes.
- `GET /api/phonetics/pronounce/{word}`: Resolves offline `cmudict` ARPABET phonemes, IPA, and simplified respelling; returns clean `found: false` when absent.
- `GET /api/phonetics/drills/symbol-match`: Generates multiple-choice phoneme symbol drills (`limit`).
- `GET /api/phonetics/drills/minimal-pairs`: Returns contrast-grouped minimal pairs (`contrast_group`, `expand`, `limit`), optionally including Zipf-filtered 1-phoneme-diff `cmudict` neighbors.

## Server-rendered pages

These routes are excluded from OpenAPI:

| Route | Behavior |
| --- | --- |
| `GET /` | `307` redirect to `/dictionary`. |
| `GET /dictionary` | Live search and shared Word Modal v4. |
| `GET /review` | Cloze review, Space reveal, 1–4 rating, intervals and progress. |
| `GET /words` | Search/filter/paginate, mastery bars, targets, and lifecycle controls. |
| `GET /chat` | Session management, character personas, target tracking, compact suggestions bar, TTS voices, and safe word capture. |
| `GET /stories` | Genre/count/optional deck picker, marked output, target validation, and word capture. |
| `GET /calibration` | A2–C2 reading calibration passages, interactive token selection, and approximate CEFR estimate. |
| `GET /media` | Subtitle/text `.srt`/`.txt` importer, *i+1* word ranking, smart summarization, and media-grounded chat launch. |
| `GET /characters` | Built-in personas, custom character CRUD, and browser speech voice preview. |
| `GET /faults` | Silent chat fault categories (`11` classes), clean-streak milestones, recent mistakes table, and drill player. |
| `GET /wordmap` | Interactive Cytoscape lexical association graph, Depth 1/2 toggle, and node re-centering. |
| `GET /phonetics` | Grouped IPA/Simple chart, CMUdict word breakdown, minimal-pair & symbol-match drills, and Web Speech playback. |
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
