# Auth, roles and API

The exported [`openapi.json`](../openapi.json) owns endpoints, request fields, and response shapes. This page owns the cross-cutting contracts those schemas do not state.

## Security & access contracts

| Area | Contract | Owner |
|---|---|---|
| Passwords | Argon2id via maintained library; ≥12 chars, no composition rules; no custom crypto. | `backend/app/core/auth/passwords.py` |
| Sessions | Random 256-bit token (hash stored only). Cookie: `httpOnly`, `Secure` outside dev, `SameSite=Lax`. Sliding idle + absolute expiry. Password change revokes other sessions (no session list/revoke API). | `core/auth/sessions.py`, `api/deps.py` |
| CSRF | `SameSite=Lax` + `Origin` check on every state-changing request; SvelteKit forwards browser `Origin` and public host; unset `ALLOWED_ORIGINS` outside dev fails closed. | `frontend/src/lib/server/api.ts`, `api/deps.py::require_same_origin` |
| Login throttling | Per-account and per-IP Postgres counters. Uniform failure responses never reveal whether a username exists. | `backend/app/services/login.py` |
| Signup mode | `SIGNUP_MODE` first-start default (`open` / `closed`; stored `instance_settings` wins). Legacy `invite` fails closed. Username + password + optional timezone (no email). | `backend/app/services/signup.py` |
| Roles & admin | `users.role` is `user` or `admin`. First admin granted via CLI (`python -m app.ops admin grant <username>`). Admin-only routes: `PUT/DELETE /v1/instance/connected-app`. No `/v1/admin/*` or `audit_log` writer. | `api/v1/instance.py`, `api/v1/connections.py` |
| Internal API boundary | Browser → SvelteKit → internal FastAPI (no CORS). Worker has no HTTP surface. | [ARCHITECTURE](ARCHITECTURE.md) |
| Scope & tenant isolation | Every repository query takes `user_id`; foreign resources return **`404`, never `403`**. | [AGENTS.md](../AGENTS.md) |
| Secrets & limits | Write-only secrets (API returns set/unset only). Bounds: `edition_pages_max`, `TDT_COMPOSE_WORKERS`, `max_profiles_per_user`, `max_avatar_bytes`. Unknown `TDT_*` env vars refused. Encrypted Spotify row lives in `instance_secrets`. | `config.py`, `config_caps.py`, `config_env.py` |
| API errors | RFC 9457 `application/problem+json` shapes and status mappings: [API errors](api-errors.md). | `backend/app/platform/errors/` |

## Account, preferences & browser proxies

- **Account page (`/profile`):** SvelteKit server loads/actions + private `/profile/avatar` proxy (`Cache-Control: private, no-store`).
- **Login onboarding flag:** `POST /v1/login` returns `onboarded: false` only when the account has no live paper and has not finished onboarding; `GET /v1/me` reports the stored completion flag.
- **Account settings (`/v1/me`, `PATCH /v1/me`):** Returns identity, username, timezone, role, onboarding flag, and optional avatar URL (never password hash). Timezone updates active paper snapshots atomically (`409 pending_job_conflict` or `schedule_unavailable` if unsafe). Password change accepts 12–1,024 chars, throttles, runs Argon2 off the event loop, and revokes other sessions.
- **Avatar (`GET/PUT/DELETE /v1/me/avatar`):** Raw PNG ≤2 MiB, non-interlaced 8-bit RGB/RGBA ≤1024×1024; validates CRCs, strips metadata, rejects animation/trailing bytes. Served with `Content-Security-Policy: default-src 'none'; sandbox`.
- **Music follows (`/v1/me/music-follows`):** Canonical MusicBrainz MBID list + session-bound write token (`X-Music-Follows-Token`, `409 music_follows_session_mismatch`). Import resolves max 25 lines at 1 req/s (`POST .../import/resolve` + `commit`); provider outage is `502 provider_unavailable`. Details: [music follows](music-follows.md).
- **Weather & appearance (`/v1/me/weather`, `/v1/me/appearance`):** Whole-object replacement requiring `X-Weather-Token` / `X-Appearance-Token` (`409 *_session_mismatch`). Weather: versioned location, `F`/`C`, `manual`/`device`. Appearance: `auto`/`day`/`night`.
- **Fetch policy & discovery (`GET/PUT /v1/me/fetch-policy`, `POST /v1/sources/discover`):** Default `stealth`; explicit `{"mode":"safe"}` opt-out restores `robots.txt` and disables stealth render/Cloudflare solving. Malformed URLs return `422 invalid_discovery_url`. Details: [plugins](plugins.md#fetch-policy-and-stealth-opt-out).
- **Browser calls:** SvelteKit `load` functions use handwritten server helpers (`frontend/src/lib/server/*.ts`). Dedicated `/api/*` proxies cap bodies, strip hop-by-hop headers, and check `Origin`. Generated client (`frontend/src/lib/api/generated/client.ts`) supplies types only.

## Sources, jobs & papers

- **Source preview (`POST /v1/sources/preview`):** Non-mutating URL/handle or `plugin_id` name preview returning typed `SourcePreviewOut` and structured `reason`. Never writes sources or echoes host-held secrets. Per-user rate-limited (`429 rate_limited`).
- **Jobs (`GET /v1/jobs/{id}`, `GET /v1/jobs/failures`, `POST /v1/jobs/{id}/cancel`):** Typed `Job.error {code, category, retryable, reason?}`. Cancellation refuses terminal jobs or any job with a `publication_requests` row (`409 job_not_cancellable`).
  - `POST /v1/papers/{id}/editions` accepts `Idempotency-Key` (1–128 visible ASCII, 24 h replay; `409 job_in_flight` or `idempotency_key_mismatch`).
  - Admission checks pending depth before enqueue: global full → `503 queue_saturated`, caller cap → `429 rate_limited` (both with `Retry-After`).
- **Paper reads & library:** `PaperOut` carries `timezone`, `as_of`, and `today`. `GET /v1/papers/{id}/status` and `/home` answer coherent observations at one `as_of`. `GET /v1/papers/{id}/library/sources` returns keyset-paginated sources (`404` for foreign papers).

## Editions, wire & replay

| Route | Purpose | Cache / error contract |
|---|---|---|
| `GET /v1/editions/{id}/plan?frame=<id>[&page=n]` · `/plan/wire` | Manifest-bound projected reader wire (judge fields stripped) | Stored gzip + strong ETag/`304`; foreign/uncomposed `404`; corrupt `503` |
| `GET /v1/editions/{id}/why` | Read-only decision ledger (`{kind, code, params}` reasons) | `private` 60 s, weak ETag/`304`; foreign `404` ([decision ledger](decision-ledger.md)) |
| `GET /v1/papers/{id}/editions/by-number/{number}?limit=` | Edition lookup + nearest older/newer neighbors (`limit` 1–100) | `private` 60 s, weak ETag/`304`; `401`/`404`/`422` |
| `GET /v1/editions/{id}/replay?level=render\|recipe` | `ReplayReceipt v1` (`render`: stored bytes + bounded 16-entry cache; `recipe`: pure recomposition, no writes/network) | `render` weak ETag/`304`; `recipe` `private, no-store`; corrupt `200` receipt; foreign `404` |
| `GET /v1/editions/{id}/pictures/{digest}` | Edition-bound stored WebP rendition | Immutable private cache, strong ETag/`304`; missing/corrupt/foreign `404` |
| `GET /v1/editions/{id}/bundle` · `/epub` | Portable frozen ZIP / linear EPUB 3 | `private, no-store`, `nosniff`; foreign `404`; corrupt `503` |
| `GET /v1/editions/{id}/verify` · `/provenance` | Artifact verification counts and inclusion links | Stored plan rows remain judge-only |

- Editions and item versions are immutable; unversioned picture responses use `private, no-cache` + ETag, while digest-addressed cut-outs and edition-bound pictures are immutable ([data model](data-model.md) · [picture facts](picture-facts.md)).
- Outbound email and public sharing are not implemented. Storage/request-size env vars live in `backend/app/config.py`, `.env.example`, and [README self-host](../README.md#self-host-with-docker).
