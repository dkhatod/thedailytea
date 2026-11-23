# ADR-0007: Login, logout, login throttling and the Origin check

- **Status:** accepted (owner, 23 November 2026, as the record of the code that ships; was: proposed)
- **Date:** 2026-10-12
- **Deciders:** unchangingConstant
- **Related:** TASK-U0002, ADR-0006, docs/auth-and-api.md §1, §3

## Context

Signup (ADR-0006) fixed the error format and the session cookie. Login and
logout reuse both. They also need brute-force limits and the CSRF `Origin`
check that docs/auth-and-api.md §1 requires and ADR-0006 left open.

## Decision

- **`POST /v1/login` `{username, password}`:** 200 `{id, username, timezone,
  role, onboarded}` and the `tdt_session` cookie. Same cookie as signup: opaque
  token, HttpOnly, SameSite=Lax, Secure outside development, Path=/, Max-Age 30
  days. Only the SHA-256 digest is stored.
- **One failure:** an unknown name, a wrong password, a disabled account and a
  malformed username all give 401 `invalid_credentials` with the same body. The
  hash check runs on every path, against a fixed dummy hash when no account
  exists, in a worker thread. Timing does not tell the cases apart.
- **No session fixation:** login always issues a new token. A session token that
  came with the request is revoked in the same transaction.
- **Hash upgrade:** a hash made with weaker Argon2 parameters is replaced after a
  successful login.
- **`onboarded`:** `users.onboarded_at IS NOT NULL`. A user who left onboarding
  early is sent back to it on the next login.
- **`POST /v1/logout`:** 204. Deletes the session row, so the token is dead on
  the server, and clears the cookie with the same attributes. Idempotent: no
  cookie, an unknown token or an expired token all give 204. It does not call
  `verify_session`, so an expired session can still be revoked and logout never
  slides the expiry.
- **Expiry:** unchanged. `verify_session` enforces a 7-day idle limit that
  slides, and a 30-day absolute maximum that does not. Tests cover both.
- **Throttle:** `auth_throttle`, no new migration. Scopes `login_ip` (default 30
  per hour) and `login_user` (default 10 per hour). Both counters are bumped on
  every attempt and committed before the password check, so failures count. The
  username key is the trimmed, lowercased input, valid or not, so a 429 does not
  say whether the account exists. Over the limit: 429 `rate_limited` and
  `Retry-After`.
- **Origin check:** a router dependency on every non-safe method (POST, PATCH,
  PUT, DELETE). With `ALLOWED_ORIGINS` set, `Origin` must be in the list.
  Without it, development accepts a missing `Origin` and requires a present one
  to match `X-Forwarded-Host` (else `Host`). Every other environment fails
  closed with 403 `origin_mismatch`. The SvelteKit server forwards the browser
  `Origin` and the host the browser used.

## Consequences

- **Lockout:** the per-user cap lets an attacker lock a victim out for up to an
  hour, because a success does not lower the count. The per-address cap bounds
  how many names one attacker can hit. Accepted for the MVP.
- **Operators:** production needs `ALLOWED_ORIGINS`. Without it, every signup,
  login and logout is a 403. This is deliberate.
- **Fixed window:** a client can double its rate across a window edge. Accepted.

## Deferred

The acceptance criterion "a logged-out user cannot read any edition or settings
page, and another user's resource returns 404" is **not built here**. No edition
or settings route exists. It needs a `current_user` dependency (cookie to
`verify_session`) on those routes. The parts it will use are in place:
`verify_session` and the user-scoped `SessionRepository`, which already returns
404 for another user's row.
