---
governs: backend/app/platform/errors/ openapi.json backend/app/main.py
verified: 2026-12-30
---

# API errors

Every REST error under `/v1` is an RFC 9457 `application/problem+json` response. The exported [`openapi.json`](../openapi.json) declares the `Problem` shape and each operation's responses; [Auth and API](auth-and-api.md) owns the cross-cutting API contracts.

| Field | Contract |
|---|---|
| `type` | Always `about:blank`. |
| `title` | Standard HTTP status phrase. |
| `status` | HTTP status; the registry fixes each code's status. |
| `code` | Stable machine-readable code from the closed catalog in `platform/errors/registry.py`. An unregistered `AppError` code logs and returns `500 internal_error`. |
| `category` | Closed set: `validation`, `auth`, `forbidden`, `not_found`, `conflict`, `precondition`, `gone`, `rate_limit`, `dependency`, `internal`, `cancelled`, `unavailable`. `unavailable` is client-synthetic and never emitted by the server. |
| `detail` | Static per code; never echoes request input or exception text. |
| `request_id` | Equals the `X-Request-ID` response header. |
| `retryable` | Fixed by category: true for `rate_limit`, `dependency` and client `unavailable`; false otherwise. |
| `errors` | Optional array of `{field, code, pointer}` for field and validation errors; at most 50 entries. |
| `errors_truncated` | `true` only when `errors` was capped at 50. |

## Field errors

`pointer` is an RFC 6901 JSON Pointer for body locations (for example `/config/token` or `/seeds/0`) and `null` for query, path, header or cookie locations. Validation errors drop the leading `body` loc and point into the body as sent: a missing or invalid `url` on `POST /v1/sources/feed` is `/url`; errors under `invalid_config` and `invalid_recipe` are prefixed `/config` and `/recipe`, and `invalid_settings` errors point under `/config` or `/secrets`. Pydantic `input` and `msg` are never echoed.

## Headers

- Every problem response carries `Cache-Control: private, no-store` and `X-Request-ID`.
- `X-Request-ID` accepts 1–64 characters from `[A-Za-z0-9._-]`; any other or missing value is replaced by a generated 32-hex id. The header and body `request_id` always match, including unhandled 500s and structured logs.
- 401 responses carry `WWW-Authenticate: Cookie realm="thedailytea"`.
- 429, 503 and 409 `job_in_flight` responses carry `Retry-After` when a wait is known; 405 preserves `Allow`.

## Status mappings

| Cause | Response |
|---|---|
| Malformed JSON body | 400 `invalid_json` |
| Schema/field validation failure | 422 `validation_error` |
| Framework 404 / 405 | 404 `not_found` / 405 `method_not_allowed` |
| Framework 413 / 415 | 413 `payload_too_large` / 415 `unsupported_media_type`; synthetic handler-test coverage only, no route emits 415 today |
| Unexpected exception | 500 `internal_error` with no exception detail |
| Extension capability unknown or mismatched contract, or shape/permission outside its kind | 422 `unsupported_capability` / `invalid_capability`; [Extensions](extensions.md) owns the rules |
| Job conflicts | 409 `job_not_cancellable` (terminal job or committed publication), `idempotency_key_mismatch` (same key, different request) or `job_in_flight` (active job for the same key; carries `Retry-After`) |
| Job admission | 503 `queue_saturated` when the global pending queue is full; 429 `rate_limited` when the caller's pending cap is full; both carry `Retry-After` |
| Owned frozen edition manifest, artifact or renderer failure | 503 `edition_manifest_invalid`, `edition_artifact_unavailable` or `edition_renderer_unavailable`; foreign or absent edition stays 404 `not_found` |
| Stored section publication refusal | 409 `section_material_unavailable` (no stored material or changed material) or 409 `section_unavailable` (missing/invalid section pack or refused composition); foreign paper/section stays 404 `not_found` and a reused idempotency key for another section is 409 `idempotency_key_mismatch` |
| `/healthz` and `/readyz` | Keep their health bodies; excluded from the Problem `default` response |

Job failures are typed `Job.error` values stored on `jobs` and exposed by job status, not Problem codes; the job-conflict 409 codes above are registered kernel codes. No route uses 207 or a second error envelope. Invalid cursors on item search and editions return 400 `invalid_cursor`.
