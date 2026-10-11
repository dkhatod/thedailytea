# ADR-0006: Signup endpoint contract

- **Status:** proposed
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
  `invalid_timezone` (422); `username_taken`, `email_taken` (409);
  `signup_closed` (403); `internal_error` (500). Request input is never echoed.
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
- `username_taken` and `email_taken` reveal that a name or address is
  registered. Signup cannot hide this without email verification (ADR-0001
  flags the issue). Mitigation is per-IP throttling, a follow-up.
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
- Per-IP signup throttling: no counter table exists yet.
