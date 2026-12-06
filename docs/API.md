# API

## Scope

P0 exposes exactly one application API operation. FastAPI also serves its generated OpenAPI schema and Swagger UI. There is no authentication layer: Lexidia is a local, single-user application, and the dependency layer selects local user ID `1` when needed. No dictionary, vocabulary, import, flashcard, chat, or home-page route is available in P0.

Base URL for the default local launcher: `http://127.0.0.1:8000`.

## Health

### `GET /api/health`

Reports process and local NLP readiness. It does not contact an LLM or any external service.

Response: `200 OK`, `application/json`.

```json
{
  "status": "ok",
  "version": "0.1.0",
  "llm_provider": "mock",
  "spacy_model_loaded": true
}
```

| Field | Type | Meaning |
| --- | --- | --- |
| `status` | string | Fixed `ok` when the application can serve the request. |
| `version` | string | Application version, currently `0.1.0`. |
| `llm_provider` | string | Configured provider name; P0 defaults to `mock`. |
| `spacy_model_loaded` | boolean | Whether the process-wide spaCy model has been loaded. Normally `true`; it can be `false` only when `NLP_LAZY_LOAD=true`. |

Example:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
```

## Generated API documentation

- `GET /openapi.json` returns the OpenAPI document. In P0 its `paths` object contains only `/api/health`.
- `GET /docs` returns Swagger UI.
- `GET /redoc` is FastAPI's standard ReDoc endpoint; it is not an application feature route.

## Errors

Domain, request-validation, and HTTP exceptions use the same envelope:

```json
{
  "error": {
    "code": "not_found",
    "message": "Resource not found."
  }
}
```

Stable domain codes are `application_error` (400), `not_found` (404), `validation_failed` (422), `conflict` (409), and `external_service_error` (503). Request parsing/validation failures use `validation_failed` (422) with a safe generic message. Unmatched routes and other Starlette HTTP errors use `http_error` with the HTTP exception's status.

For example, `/` and `/api/dictionary/search` intentionally return `404` in P0; they are not stubs.

## Conventions for later phases

The current implementation establishes synchronous `def` route handlers, service-layer business logic, Pydantic response schemas, request-scoped SQLAlchemy sessions, and consistent domain errors. These conventions do not authorize adding later-phase endpoints before their phase gate.
