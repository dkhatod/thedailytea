---
governs: backend/app/api/errors.py backend/app/main.py openapi.json
verified: 2026-12-22
---

# API errors

Every REST error under `/v1` is an RFC 9457 `application/problem+json` response. The exported [`openapi.json`](../openapi.json) declares the `Problem` shape and each operation's responses; [Auth and API](auth-and-api.md) owns the cross-cutting API contracts.

| Field | Contract |
|---|---|
| `type` | Always `about:blank`. |
| `title` | The code in sentence case (underscores become spaces). |
| `status` | HTTP status. |
| `code` | Stable machine-readable error code. |
| `detail` | Safe static detail; never echoes request input or exception text. |
| `errors` | Optional array of `{field, code}` for field and validation errors; never the offending value. |

## Field errors

Validation errors come from Pydantic's field path (leading `body` dropped, dotted) and error type only; `input` and `msg` are never echoed.

## Headers

- `X-Request-ID` is set on every response: the incoming header value when supplied, otherwise a generated 32-hex id; structured logs carry the same id.
- `Retry-After` is sent when an `AppError` carries a retry wait.

## Status mappings

| Cause | Response |
|---|---|
| `AppError` | Its declared HTTP status and `code`; optional `errors` and `Retry-After`. |
| Request validation failure | 422 `validation_error` with field errors. |
| Unexpected exception | 500 `internal_error`; the log names only the exception class. |

No route uses 207 or a second error envelope. Per-operation statuses and codes are in `openapi.json`.
