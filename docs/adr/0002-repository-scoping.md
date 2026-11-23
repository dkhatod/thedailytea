# ADR-0002: Repository scoping is enforced at construction

- **Status:** accepted (owner, 23 November 2026, as the record of the code that ships; was: proposed)
- **Date:** 2026-10-08
- **Deciders:** dkhatod
- **Related:** PLAN-foundation step 11, docs/data-model.md §8,
  docs/ARCHITECTURE.md §5, docs/auth-and-api.md §3, ADR-0001

## Context

`docs/data-model.md` §8 states the invariant:

> Every repository query takes a `user_id` scope. There are no unscoped reads,
> and tests assert this.

`docs/auth-and-api.md` §3 adds the failure shape: another user's resource
returns **404, not 403** for a `user` role, so a caller cannot probe for the
existence of another user's data.

The backend does not use an ORM. Queries are raw SQLAlchemy `text()` statements
against the schema Alembic owns; there is no SQLAlchemy `Table` metadata to hang
a scope off. Step 10 put auth SQL directly in `app/core/auth/service.py`, which
deferred the repository layer to this step. The deferral is now due, and the
shape chosen here is inherited by every future repository.

## Decision

We will make the **constructor** carry the scope and the **test harness** prove
it.

- `BaseRepository(session, *, user_id)` is the parent of every user-scoped
  repository. `user_id` is keyword-only and has no default, so an unscoped
  repository cannot be constructed.
- Subclasses run SQL that filters `user_id` in the `WHERE` clause. The scope is
  data, not a post-fetch check.
- A row that is missing *or* another user's raises `NotFoundError`
  (`http_status = 404`). The two cases are deliberately indistinguishable.
- `backend/tests/test_repositories.py` seeds two users and asserts every read
  and by-id write path reports not-found for the other user's rows.
- Queries with no `user_id` to scope by stay in services: `verify_session`
  (keyed by token digest), `purge_expired_sessions` (global worker sweep), and
  the admin role operations. They are documented as exceptions, not silently
  unscoped.

`SessionRepository` is the first subclass and the worked example.

## Consequences

### Positive

- No unscoped read can be *constructed*; the first half of §8 holds by signature.
- 404-not-403 is mechanical: a scoped query that matches nothing raises the
  same error whether the row is absent or another user's.
- The invariant is a running test, not a review comment ("sensors over guides").

### Negative

- The scope is convention for arbitrary queries, not a type guarantee: a
  subclass can still write a custom query that forgets `AND user_id`. Only the
  two-user test catches that, and only for paths it exercises.
- `NotFoundError` carries an HTTP status in the repository layer. Acceptable
  here because errors already carry `code`/`http_status` (ADR-shaped in
  `app/core/errors.py`), but it does couple the layer to the API contract.

### Neutral

- Repositories stay a thin layer over `text()`. No ORM is introduced.
- A future feature module adds its own repositories; the base is unchanged.

## Alternatives considered

- **A generic scoped query builder** (`get(id)`/`require(id)` that appends the
  scope). Rejected for now: heterogeneous queries (joins, ordered lists) cannot
  use it, and it adds indirection before there is repetition to remove. Revisit
  when a second repository shows the same shape.
- **SQLAlchemy Core `Table` metadata plus a `_scoped(select)` helper.** Rejected:
  it duplicates the schema Alembic already owns and adds a metadata layer to
  maintain. Strongest guarantee, highest cost, and not needed at this size.
- **Ownership checks in the API layer** (fetch by id, then compare `user_id`).
  Rejected: it is the 403-shaped mistake §3 names, and it keeps an unscoped read
  alive in the codebase.

## References

- `docs/data-model.md` §8 (Invariants) — the scoping rule
- `docs/auth-and-api.md` §3 (API conventions) — 404, not 403
- `docs/ARCHITECTURE.md` §5 (System overview) — backend layering
- `backend/app/repositories/base.py`, `backend/app/repositories/sessions.py`
- `backend/tests/test_repositories.py` — the two-user harness
