# ADR-0001: Username is the primary identifier; email is optional

- **Status:** accepted
- **Date:** 2026-10-07
- **Deciders:** dkhatod
- **Related:** TASK-0002, docs/schema.md, docs/auth-and-api.md, docs/data-model.md

## Context

The MVP design makes `users.email` (unique, not null) the account identifier:
signup, login, and admin password reset all key off email. But the MVP does
not use email for anything functional — outbound email is deferred
(`docs/auth-and-api.md` §1: "password reset goes through the admin"), and a
`Mailer` interface is only reserved.

For a self-hosted application, forcing a real email address onto the login
name is friction and a privacy cost the design does not need. Users of a
private instance gain nothing from registering an email that never sends
anything. The identifier swap is cheapest now, before accounts exist.

## Decision

We will make **username** the primary identifier and **email** an optional
profile field.

- `users.username TEXT NOT NULL UNIQUE` replaces `email`.
- Format: `^[a-z0-9_]{3,24}$`, enforced by a `CHECK` constraint. Stored
  lowercase; comparisons case-insensitive; input is normalized to lowercase
  at the API layer.
- `admin` is a reserved username (rejected at signup).
- `users.email TEXT` is nullable, editable in settings via `PATCH /me`, with a
  partial unique index (`UNIQUE WHERE email IS NOT NULL`) so it remains
  usable later for password reset and `Mailer` without being mandatory.
- Login is username + password. Uniform failure responses apply unchanged,
  now phrased for usernames: they reveal nothing about whether a username is
  registered.
- Admin password reset addresses accounts by username.

## Consequences

### Positive

- Self-hosted users can run a full instance with no real email in the
  database (fits the self-hostable, no-lock-in principle).
- Nothing downstream breaks: every repository query scopes by `user_id`, so
  only signup, login, onboarding, and admin reset change surface.
- Future email features (`Mailer`, password-reset links, OAuth/OIDC behind
  `AuthProvider`) can adopt the optional email field with no schema change.

### Negative

- Username collisions are a real UX problem; the rules above (charset,
  length, reserved word, case-insensitive) pin the answer but collision
  messaging must be careful not to aid enumeration beyond the uniform-failure
  rule.
- Two fields (username, email) where there was one; settings UI gains a field.

### Neutral

- Brute-force throttling is per-account and per-IP and is unaffected.
- Invites, sessions, and scoping invariants are unaffected.

## Alternatives considered

- **Keep email required:** rejected. No MVP feature consumes email, and it
  imposes a privacy cost on self-hosted users.
- **Username and email both required:** rejected. Same cost, none of the
  benefit, since email sends are deferred.
- **Defer the decision:** rejected. It is cheapest now (docs + one migration,
  no account data); after users exist it becomes a data migration.

## References

- `docs/schema.md` — users DDL
- `docs/auth-and-api.md` §1 (AuthProvider, Mailer reservation)
- `docs/data-model.md` §2 (Identity and instance)
