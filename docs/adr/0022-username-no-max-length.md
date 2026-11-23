# ADR-0022: Remove the username maximum length

> Renumbered 2026-10-24 from 0008, which collided with ADR-0008 (persistence).
> Dates, not numbers, order the decisions.

- **Status:** accepted (owner, 23 November 2026, as the record of the code that ships; was: proposed)
- **Date:** 2026-10-14
- **Deciders:** unchangingConstant
- **Related:** ADR-0001, ADR-0006, docs/auth-and-api.md §1, docs/data-model.md

## Context

ADR-0001 fixed usernames at `^[a-z0-9_]{3,24}$`. The owner wants no maximum
length. The cap lived in four places: the `users_username_format` CHECK, the
`_USERNAME_RE` pattern, `max_length=64` on the signup and login request models,
and `maxlength="24"` on the register form.

## Decision

We will remove every upper bound on usernames. The rule becomes
`^[a-z0-9_]{3,}$`, lowercase, `admin` reserved. Migration `000000000003`
replaces the CHECK. The API models, the form and the user-facing message drop
the cap too. ADR-0001 is amended, not superseded: the charset, minimum and
reserved name stand.

## Consequences

### Positive
- Long handles and generated names are valid.

### Negative
- Input is no longer bounded by the field. Only the request body size cap
  limits it.
- `users_username_key` is a btree index. Postgres rejects an entry over about
  2.7 KB, so a username that long fails on `INSERT` with an unmapped
  integrity error (500, not 422). Open question: map this, or keep a large cap.
- The downgrade fails once a username longer than 24 characters exists.

### Neutral
- `auth_throttle` hashes its key, so long names do not affect throttling.

## Alternatives considered

- **Keep a generous cap (for example 255):** not chosen; the request was for no
  maximum. It remains the safer option.
