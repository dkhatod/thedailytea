# ADR-0006: Signup endpoint contract

- **Status:** accepted
- **Date:** 2026-10-11
- **Deciders:** unchangingConstant
- **Related:** TASK-U0001, ADR-0001, docs/auth-and-api.md §1-4

## Context

The backend had the auth core and the schema but no HTTP layer. `POST /v1/signup`
is the first route, so it fixes three contracts that later routes copy: the
error format, the session cookie, and how signup mode gates account creation.

## Decision

- **Request:** `{username, password, email?, timezone?}`. Unknown fields are
  rejected (422), so a client cannot choose `role`. Role is always `user`;
  admins come from the CLI only.
- **Field rules:** username is trimmed, lowercased, `^[a-z0-9_]{3,24}$`, and
  `admin` is reserved. Email is optional and loosely checked. Timezone must be
  a known IANA name and defaults to `settings.timezone`. Password follows
  `validate_password`, then Argon2id, hashed off the event loop.
- **Errors:** RFC 9457 `application/problem+json` with a stable `code`:
  `validation_error`, `invalid_username`, `password_policy`, `invalid_email`,
  `invalid_timezone` (422); `username_taken` (409);
  `signup_closed` (403); `rate_limited` (429, with `Retry-After`); `internal_error` (500). Request input is never echoed.
- **Duplicates:** the `INSERT` runs and the violated constraint decides the
  code. There is no check-then-insert, so concurrent signups yield one 201 and
  one 409.
- **Signup mode:** `instance_settings.signup_mode`, else `settings.signup_mode`.
  Only `open` allows signup. `invite` and `closed` return 403 `signup_closed`
  until invites exist. An unreadable stored value means closed.
- **Session cookie:** `tdt_session`, value is the opaque 256-bit token from
  `tokens.new_session_token()` (`token_urlsafe(32)`). It encodes nothing; the
  server stores only its SHA-256 digest. `HttpOnly`, `SameSite=Lax`, `Path=/`,
  no `Domain`, `Secure` when `settings.cookie_secure`, `Max-Age` 30 days (the
  absolute TTL). FastAPI sets it; the SvelteKit proxy must forward it
  unmodified. The token is never in the response body.
- **Transaction:** user insert and first session are one transaction, committed
  by the route.
- **Import contract:** "Entry points do not touch repositories or models" now
  sets `allow_indirect_imports = true`. As written it was transitive, which
  made `api -> services -> repositories` impossible, the shape ARCHITECTURE §5
  requires. Direct imports of repositories from `app.api`, `app.main` and
  `app.worker` stay forbidden.

## Consequences

### Positive
- Stable codes the generated client can switch on.
- No cookie content to forge or decode; revocation takes effect immediately.

### Negative
- `username_taken` reveals that a name is registered. Signup cannot hide this
  without making the username unreachable (ADR-0001 flags the issue). The
  per-client rate limit bounds how fast a name list can be tested.
- A taken email is **not** reported. The account is created without the email
  and the response has no `email` field, so both outcomes look alike. A user
  who typed a taken email does not learn this at signup. Email is unused in the
  MVP; the `PATCH /me` email change will need its own answer.
- An instance in `invite` mode cannot sign anyone up until invites land.

### Neutral
- `UserRepository` is deliberately not user-scoped: a signup has no `user_id`.
  It only creates.

## Alternatives considered

- **Uniform response for duplicates:** rejected for the MVP. It needs email
  verification to be useful.
- **Return the token in the body and let the proxy set the cookie:** rejected.
  `cookie_secure` lives in backend settings, and a body token is one more place
  for it to leak.
- **Signed or JWT cookie:** rejected. It would put state in the cookie and make
  revocation harder.

## Open items

- Origin check (docs/auth-and-api.md §1) is **not implemented**: there is no
  setting for the allowed origin. Needs a config field first.
- Login throttling reuses `auth_throttle` and is not built yet.

## Rate limit and onboarding

- Table `auth_throttle (scope, key, window_start, attempts)`, migration
  `000000000002`. `key` is a SHA-256 of the client address. Fixed one-hour
  window. One upsert counts the attempt, so concurrent requests cannot share a
  count. The count is committed before signup runs, so failed signups count.
- Limit: `SIGNUP_ATTEMPTS_PER_HOUR` (default 10) per address. Over the limit:
  429 `rate_limited` and a `Retry-After` header.
- The address is the last `X-Forwarded-For` entry, else the socket peer.
  FastAPI is internal-only, so the SvelteKit proxy must append the real client
  address. Earlier entries are client-supplied and ignored. The proxy sends the
  header only when `getClientAddress()` is defined: an `undefined` value would
  stringify, and every anonymous client would then share one bucket. The
  contract is pinned by `backend/tests/test_signup_review.py`.
- The window is a fixed one-hour bucket, so a client can make `2 x limit`
  attempts straddling a boundary. Accepted for the MVP; a sliding window or
  token bucket is the upgrade path if it ever matters.
- The 201 body carries `onboarded: false`. The web app sends the user to
  `/onboarding` (US-5). That redirect is frontend work and is not built.
