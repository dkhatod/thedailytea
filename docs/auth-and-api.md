# Auth, roles and API

**TL;DR:** source of truth for auth flow, roles, API conventions, endpoints and instance configuration — stored instance secrets win over environment values except the encryption key itself.

> Source of truth for: auth flow, roles, API conventions, endpoints, instance
> configuration.

## 0. Instance configuration

Two homes, one rule: a credential the instance needs may be stored encrypted in
`instance_secrets` (ADR-0128) or injected as an environment variable. The stored
row wins; the environment is the fallback for deployments whose platform injects
secrets at boot. A row that will not decrypt is an error, never a silent
fallback. `SECRETS_KEY` is the exception — it is the key, so it lives only in the
environment.

Instance-wide credentials are written at `PUT /v1/instance/connected-app` and
forgotten at `DELETE`, both **admin-only** (`role_required`, 403 for anyone
else). Any signed-in reader may `GET` the same route: it says whether Connect is
offered and where the sign-in returns to, with the client id masked and the
secret never present. The first admin comes from
`python -m app.ops admin grant <username>`, so a deployment cannot be locked out
of its own settings.

## 1. Auth

- **Passwords:** Argon2id via a maintained library; minimum length 12, no
  composition rules. We write no cryptography.
- **Sessions:** random 256-bit token, only its hash stored. Cookie is
  `httpOnly`, `Secure` outside local dev, `SameSite=Lax`. Sliding idle expiry
  plus an absolute maximum. A password change revokes other sessions, and users
  can list and revoke their sessions.
- **CSRF:** `SameSite=Lax` plus an `Origin` check on every state-changing
  request, enforced in the SvelteKit proxy and again in FastAPI.
- **Brute force:** per-account and per-IP login throttling with counters in
  Postgres. Failure responses are uniform and do not reveal whether a
  username is registered.
- **How FastAPI trusts requests:** it is internal-only, and the session cookie
  forwarded by the SvelteKit proxy is the credential. The worker has no HTTP
  surface.
- **`AuthProvider` interface:** username and password is the only implementation.
  OAuth/OIDC or passkeys can be added behind it.

### Account settings

`/profile` is the account page, not a paper configuration page. It uses
SvelteKit server loads/actions and the private `/profile/avatar` proxy. Account
responses and profile pages use `Cache-Control: private, no-store`.

- `GET /v1/me` returns the current user's id, username, timezone, role,
  onboarding flag and optional private avatar URL; never a password hash.
- `PATCH /v1/me` accepts only non-null username/timezone fields. Username
  normalization and uniqueness follow signup rules. A timezone change updates
  active paper schedule snapshots and next compose slots in the same transaction.
- `POST /v1/me/password` requires the current password and a new password of
  12–1024 characters. Guesses use login throttling. Argon2 verification and
  hashing run off the event loop. Other sessions are revoked; this session stays.
- `GET/PUT/DELETE /v1/me/avatar` reads, replaces or removes only the caller's
  private avatar. PUT accepts raw PNG bytes, at most 2 MiB by default, with
  non-interlaced 8-bit RGB/RGBA pixels up to 1024 × 1024. The API validates CRCs,
  bounds decompression, strips metadata and rejects animation/trailing data.
  Writes use atomic replacement. Avatar reads are not public file serving.
- `GET /v1/me/weather` returns `{user_id, write_token, saved, preferences}` for the
  signed-in user. Preferences contain a nullable versioned location, an `F` or
  `C` unit, and a top-level `mode` of `manual` or `device`. An unsaved account
  defaults to no location, `F`, and `manual`. `PUT /v1/me/weather` replaces the
  full preferences and requires `X-Weather-Token` from a read in the same
  session. A missing or mismatched token returns 409 `weather_session_mismatch`
  without saving or returning the location. Expired sessions return 401.
  The token is opaque, bound to the session rather than the user ID, and is not
  the session cookie. Older payloads that omit `mode` default to `manual`, even
  when replacing a device preference. A null location requires `manual` mode.
  Responses are private and no-store; mutations require the origin check.
  Both methods count as authenticated session activity, subject to the usual
  cooldown-limited idle-expiry touch. The browser uses the SvelteKit proxy,
  serializes writes across panel remounts, and never retries a rejected write
  under a different session.
  Legacy device preferences are not automatically imported into an account.
- `GET /v1/me/appearance` returns `user_id`, `saved`, `preferences` and an
  opaque session-bound `write_token`. An unsaved account defaults to
  `{"time_preference": "auto"}`; valid choices are `auto`, `day` and `night`.
  `PUT /v1/me/appearance` replaces the preference and requires the token in
  `X-Appearance-Token`; a missing or mismatched token returns 409 without a
  write. An explicit legacy import sends `If-None-Match: *` and returns 412
  without a write if a preference already exists. Responses are private and
  no-store. Both methods count as authenticated session activity and are
  eligible for the usual cooldown-limited sliding-idle-expiry touch. The browser
  uses the SvelteKit proxy and refreshes the account preference after client
  navigation. Appearance controls stay disabled until the active account is
  known; pending selections finish before a refresh. Mutations require the
  origin check.
- With JavaScript, the profile form resizes PNG/JPEG/WebP locally and converts
  to PNG before upload. Without JavaScript, upload a PNG within the API limits.
  Origin checks apply to mutations at both boundaries. No paper switcher is added.

Storage and request-size configuration are owned by
`docs/testing-and-deployment.md` §2. Reserved outbound email/reset and public
sharing seams remain unimplemented.

## 2. Roles

`users.role` is `user` or `admin`. The first admin is created **from a CLI
command**, never from the web, and an instance with no admin shows a
setup-instructions page instead of a login form.

**Admins can:** list, disable and re-enable users and change roles; create and
revoke invites; reset a user's password (a one-time link shown to the admin
once, which revokes that user's sessions); change signup mode and quotas; view
operational metadata (plugin and model load status, queue health, failing
sources instance-wide); **read any user's papers, sources, layouts, editions
and cuts**.

**Admins cannot:** see passwords or encrypted secrets in plaintext, or install
plugins or models from the web. Plugin code installation stays operator-only on
the filesystem (see `docs/plugins.md`).

**Admin content reads are logged.** Every read of another user's content
through an admin route writes an `audit_log` row: actor, target user, resource,
time. Reads through ordinary user routes are not logged this way. The log
records the access, not the content.

**Limit, stated plainly in the docs:** this is access control *inside the app*.
Whoever operates the server and holds `SECRETS_KEY` can still read the database.

**Guardrails:** the last active admin cannot be demoted or disabled; disabling
a user revokes sessions and makes the worker skip their schedules and sources;
admin actions go to `audit_log`. Role checks live in a FastAPI dependency. A
hidden UI link is not a permission.

**Signup modes** (`instance_settings`): `open`, `invite` (needs a valid invite
token), `closed` (accounts created by an admin with a one-time password link).
The dev compose file defaults to `open`; the docs say to change it before
exposing an instance publicly, because every user can make the server fetch
URLs.

## 3. API conventions

- REST/JSON under `/v1`. Pydantic models define the OpenAPI schema, exported to
  a committed `openapi.json`. **CI regenerates the TypeScript client and fails
  on any diff.**
- Errors are RFC 9457 `problem+json` with a stable machine-readable `code`.
- Ownership: every resource is scoped to the current user in the repository
  layer. Another user's resource returns **404, not 403** for a `user` role.
  The `admin` role may read any user's content, and the read is logged.
- Cursor pagination on lists. Editions are immutable, so reads send long-lived
  `private` cache headers (`max-age=3600, immutable`); a matching `If-None-Match`
  (single tag, comma list or `*`, compared weakly) answers **304** with no body
  (RFC 9110 §13.1.2), and every such read states `Vary: Accept-Encoding`. One
  validator rule: a **strong** ETag names the exact bytes of the representation sent
  (RFC 9110 §8.8.3.3), so a read that owns its coding has distinct strong tags per
  coding — the plan's gzip and identity representations differ (`/plan` compresses
  explicitly, `/plan/wire` serves the publish-time stored bytes), as do SSR HTML's.
  `/plan/wire` opts out of the gzip middleware: `encoding=identity` stays canonical JSON
  with its identity strong ETag even when the client sends `Accept-Encoding: gzip`, and
  the middleware emits one `Vary: Accept-Encoding` token.
  JSON reads compressed by the API's gzip middleware (`app/http_compression.py`,
  answers above 1 KB) name a **weak** ETag (`W/"…"`) shared by both codings, because
  the middleware picks the coding after the route returns. Both the plan route and that
  middleware parse `Accept-Encoding` q-values with RFC 9110 explicit-vs-wildcard
  precedence through one rule (`app/http_caching.accepts_gzip`): `gzip;q=0` and
  `gzip;q=0, *` stay identity, `*`, `GZIP` and `gzip;q=0.5` answer gzip; the middleware
  normalises any accepted header to `gzip` before Starlette's stock `GZipMiddleware`
  tests the literal substring. Brotli is not run per request. The edition list is
  `private, max-age=60`.
- The reader's open path resolves an edition by number in one call:
  `GET /v1/profiles/{id}/editions/by-number/{number}` (edition, nearest older/newer
  neighbours, newest sidebar page — another reader's paper is 404). Its payload mixes
  the immutable match with the mutable `recent` sidebar, so it is `private,
  max-age=60` and never `immutable`.
- Secrets are write-only. The API returns only `has_secret: true`.
- Configurable size and count caps: layout JSON, source config, sources per
  user, papers per user.

## 4. Endpoints (MVP)

| Area | Endpoints |
|---|---|
| Auth and account | signup, login, logout, `GET/PATCH /me`, change password, list and revoke sessions |
| Papers | CRUD on `/profiles`, including schedule; `PUT .../layout` validates on save; `GET /profiles/{id}/status` (why the paper is late or missing: one status reason plus notes; ADR-0044, docs/composition.md §5) |
| Preview and compose | `POST .../preview` (dry run, nothing stored); `POST .../editions` (compose now, **202** with a job ID, UI polls); `GET /jobs/{id}` (poll; the caller's own jobs, 404 otherwise; a failed job states `error` — the code — and `reason` — `{kind, code, params}`, e.g. the stage a curated paper could not be printed at) |
| History | `GET .../editions`, `GET .../editions/by-number/{number}` (read-path-1: the edition summary, its nearest older/newer neighbours and the newest sidebar page in one call), `GET /editions/{id}`, `GET /editions/{id}/cuts`, `GET /editions/{id}/plan?frame=<id>[&page=<n>]` (one frame's reader plan for a curated edition: the projection in `app.services.reader_plan` with its judge fields dropped, gzip or identity with a strong per-coding ETag, `Vary: Accept-Encoding` and a bodiless 304 on `If-None-Match`; `page` answers one page slice; another reader's edition, an uncomposed frame or an unknown page is 404 — ADR-0089 §6, ADR-0197), `GET /editions/{id}/plan/wire?frame=<id>[&page=<n>][&encoding=gzip\|identity]` (the internal hop's stored gzip bytes or identity page-plan document, each with its own strong ETag; the SvelteKit route requests `Accept-Encoding: identity` and sets `Content-Encoding` from `X-Plan-Encoding`) |
| Saved reading | `GET /item-versions/{item_version_id}` (exact owned version); `GET /items/{item_id}/latest-version` (explicit latest-saved attachment; ADR-0027). Payload blocks are returned unchanged; foreign/missing targets are 404. `POST /items/search` (read-only JSON search; ADR-0028) pages all owned stored reading, including uncomposed and archived-source items, over deterministic latest versions. Literal keywords match title, current source name, summary and textual body/list blocks; result rows contain metadata only, no total count. |
| Notebook appearance | `GET/PUT /notebook/prefs` (ADR-0026); authenticated account defaults, no device geometry. GET distinguishes no row from an unavailable service; `PUT ?only_if_unset=true` is atomic, explicit legacy import. |
| Reader | `GET/PUT /reader/prefs`; `POST /editions/{id}/reads` (an open), `PUT /editions/{id}/reads/{item_id}` (every other act on one printed piece: seen unopened, a quick leave, a depth in basis points, a dismissal; one monotonic merge into one row, ADR-0096 amendment 1 §4.1), `DELETE /editions/{id}/reads/{item_id}`, `GET /editions/{id}/reads`, `DELETE /reads` (forget what I opened: clears reads, depth and passes; dismissals survive); `GET /items/{item_version_id}/highlights`, `POST /highlights`, `PATCH /highlights/{id}`, `DELETE /highlights/{id}` |
| Sources | CRUD on `/sources`; `POST /sources/substack` (handle or URL → `rss` source in a paper, ADR-0009); `POST /sources/feed` (any RSS or Atom link); `POST /sources/plugin` (a plugin source with its config document, schema-validated, secrets refused, defaults applied; verify-on-add like the feed); `GET`/`POST /recipes`, `PATCH /recipes/{id}` and `DELETE /recipes/{id}` (the caller's saved web recipes); `POST /recipes/preview` (one dry run of an unsaved recipe; stores nothing, rate-limited); `POST /recipes/inspect` (read a page once and hold the document in an in-process page tab under an opaque, per-reader token; answers the repeated blocks on it and spends the same hourly budget as preview); `POST /recipes/probe` (resolve a recipe against a held tab: no network, no rate, no write, and `410 page_expired` when the tab is gone, which the reader clears by reading the page again); `POST /sources/recipe` (install a saved recipe as a `web_recipe` source); `GET /plugins` (every loaded plugin from the worker-recorded catalog: id, name, version, config schema, fetch budget — the setup card builds its form from it); `DELETE /sources/{id}` (soft delete); `GET`/`PUT /sources/{id}/settings` (schema-driven config, write-only secrets, ADR-0014); `PUT /sources/{id}/tags` (the reader's tags on one source) and `PUT /sources/tags` (one tag across many sources; no surface uses it yet); a tag is a `sources.tags` entry and a section routes by it, case-folded (TASK-DK0102); `GET /profiles/{id}/sources`; link to papers with alias, priority, mute; `POST /sources/{id}/fetch`; `GET /sources/{id}/runs` |
| Catalog and presets | `GET /catalog` (static starter suggestions), `GET /presets` (paper presets) |
| Sharing | `GET .../export`; `POST /profiles/import` with a `dry_run` flag |
| Pictures and plates | `GET /v1/items/{item_id}/picture?url=&width=` (ADR-0090 §2/§4) and `GET /v1/items/{item_id}/cutout?url=/cutouts/<digest>.webp` (ADR-0125): both are item-scoped, both 404 for another reader's item, a url the item does not hold, or a shape that is not a reference; both are proxied by SvelteKit (`/api/pictures/…`, `/api/cutouts/…`) and cache `private, immutable`. The cut-out route additionally requires the plate's sidecar to recompute to the digest it names and to name a source that is exactly one of the item's stored pictures. |
| Onboarding | `GET /onboarding/paper` (prepare the paper with its starter sources; idempotent), `POST /onboarding` (build the first edition), `GET /onboarding/catalog` (the static starter suggestions) |
| Connected accounts | `GET /connections/providers` (which providers this instance can connect), `GET /connections` (never tokens), `POST /connections/{provider}/start` (begin a sign-in; answers the provider page), `POST /connections/{provider}/callback` (finish it; called by SvelteKit with the session), `POST /connections/{id}/disconnect` (ADR-0118, `docs/connect-spotify.md`) |
| Ops | `/healthz`, `/readyz` (unauthenticated); `/v1/admin/*` |

## 5. SvelteKit side

Page `load` functions call the API on the internal network through the generated
client, forwarding the session cookie. A catch-all `/api/*` proxy serves
browser-initiated calls (strips hop-by-hop headers, caps body size, performs the
Origin check). The app sets security headers including a strict CSP.

**The read path (`frontend/src/hooks.server.ts`, read-path-1).** The built server gzips
SSR HTML at the default level and names a strong ETag over the bytes sent (so the gzip
and identity tags differ); the hook answers a matching `If-None-Match` — single tag,
comma list or `*` — with a bodiless 304, because SvelteKit's own 304 matches only one
tag. The edition page carries
`Cache-Control: private, max-age=300, stale-while-revalidate=86400` and
`Vary: Accept-Encoding`. The edition route preloads the curated plan
(`as="fetch"`, `crossorigin="use-credentials"`, `media="(min-width: 700px)"`) at the
reader's first request (`?page=1`) and the two curated house faces of the first sheet,
and emits one **moderate** `<script type="speculationrules">` prefetch for the
neighbouring older edition only — never the archive. The plan route
(`/api/editions/[id]/plan/[frame]`) streams the API's publish-time gzip bytes with
`Content-Encoding: gzip` (or canonical JSON for a browser without gzip), keeps the
API's **strong per-coding ETag** over those exact bytes — so the gzip and identity
tags differ — under `Cache-Control: private, max-age=31536000, immutable` and
`Vary: Accept-Encoding`, and passes `If-None-Match` (tag, list or `*`) to the API's
bodiless 304. The internal hop requests `Accept-Encoding: identity`, so nothing
compresses the stored bytes on read. The
server-rendered reading-order edition is not hidden from JavaScript readers: it is
the first frame until the reader has a frame and a plan, so opening an edition shows
paper before hydration. Off-screen curated sheets use `content-visibility: auto` with
`contain-intrinsic-size`, curated faces use `font-display: swap`, and the page-1
picture is `fetchpriority="high"`.

Notebook appearance uses the dedicated SvelteKit `/api/notebook/prefs` route
(GET/PUT). It forwards the session, browser Origin and public host to the
internal API, preserves the upstream status, and sends `Cache-Control: private,
no-store`. The `/notes` server load reads account appearance alongside notes;
a failed preference response never triggers a default write. Seven closed,
bounded fields are stored: theme, accent, writing font, size, page width, list
density and source editor mode. Pane visibility and margin width remain local,
keyed by the authenticated account id rather than a session token. Ordinary
appearance edits are serialized per page and use last-accepted-write semantics
across devices; this is not collaborative field merging. API failure is shown
separately from note saving, with explicit retry. Legacy browser appearance is
imported only by a deliberate action and only if the account still has no row.

Saved-source inspection uses the dedicated `/api/item-versions/{id}` and
`/api/items/{id}/latest-version` SvelteKit proxies. These and annotation CRUD
forward the authenticated session, mutation Origin and public host through the
same internal API helper; responses use `Cache-Control: private, no-store`.
An unavailable annotation list or failed deletion retains its non-success status,
not a successful empty list/deletion. The notebook offers retry without replacing
the current writing or silently substituting another source version.

Saved-reading discovery uses the authenticated JSON `POST /api/items/search`
proxy (ADR-0028), forwarding the session, browser Origin and public host to the
internal read-only search. Search terms stay out of URLs and appearance storage.
Non-success and malformed upstream responses remain failures, never empty results.
Both writing-side Sources and the margin open the same bounded discovery view.
Preview does not attach; explicit item attachments use the existing kept-material
API and preserve the writing target and search context. Initial kept loading is
not an outage; known attached state remains usable while a refresh waits.

## 6. Instance configuration

One typed settings object from environment variables: `DATABASE_URL`, optional
`DATABASE_DIRECT_URL` (see `docs/testing-and-deployment.md`), `SECRETS_KEY`,
`SIGNUP_MODE` (first-start default), `SIGNUP_ATTEMPTS_PER_HOUR`, `LOGIN_ATTEMPTS_PER_IP_PER_HOUR`,
`LOGIN_ATTEMPTS_PER_USER_PER_HOUR`, `ALLOWED_ORIGINS` (required outside development), `PLUGINS_DIR`, `MODELS_DIR`, optionally `PUBLIC_BASE_URL`, `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET` (all three set: users can Connect Spotify; `docs/connect-spotify.md`), and the caps
above. The app fails fast at startup if a required value is missing or invalid.
Secrets, paths and database URLs are env-only and never editable from the web.

**Not in the MVP:** API tokens for third-party clients, public or unauthenticated
edition links, social login, outbound email. A `Mailer` interface is reserved
(SMTP the likely first implementation). Until then, password reset goes through
the admin.
