# ADR-0008: Persistence — SQLAlchemy Core expressions with mirrored table definitions

- **Status:** accepted (owner, 23 November 2026, as the record of the code that ships; was: proposed)
- **Date:** 2026-10-13
- **Deciders:** dkat
- **Related:** TASK-DK0003, ADR-0004, ARCHITECTURE.md §5, docs/schema.md

## Context

Repositories had grown on raw `text()` SQL: string concatenation of
`%s`-placeholders, hand-written JSON serialization, and no shared typed
representation of the schema. `app/models/` existed as an empty placeholder.
The editions list endpoint needed a composite index (cursor pagination) and
composable query filtering, which string SQL makes brittle.

The layering contract (`api` → `services` → `repositories`, enforced by
`import-linter`) was already in place; what was missing was a written
convention for *how* repositories write SQL.

## Decision

We will persist with **SQLAlchemy Core expressions** (no ORM), following these
rules:

1. **Repositories use `select()` / `insert()` / `Table`** from SQLAlchemy
   Core. Parameters are bound by the driver; no string interpolation of
   values.
2. **`app/models/` mirrors `docs/schema.md`.** Every table in the schema
   contract has a matching `Table` definition (columns, types, PKs, FKs,
   checks). `models/` defines no schema of its own: it is a typed view of
   the contract, and migrations + `docs/schema.md` remain the source of truth
   (ADR-0004).
3. **Raw `text()` is reserved for SQL that Core cannot express** — `FOR
   UPDATE`, `DISTINCT ON`, and Postgres-specific statements — with the same
   bound-parameter discipline.
4. **One repository module per aggregate** (`editions`, `jobs`, `profiles`,
   …), split into a **Read** and a **Write** repository class per aggregate.
   Writes are `insert()` + `executemany` with `on_conflict_do_nothing` for
   idempotency.
5. **Services own domain decisions** and assemble row values; repositories
   own SQL. Entry points never import repositories (import-linter contract).

## Consequences

### Positive
- Typed, composable queries: conditional `where()` clauses, scalar-subquery
  counts, no `CAST(... IS NULL)` style workarounds.
- `Base` is wired into `alembic/env.py`, so future `autogenerate` can diff
  `models/` against the live DB to *detect drift* (migrations are still
  hand-written).
- The Read/Write split makes idempotency and scoping obligations local to one
  class each.

### Negative
- Two representations of the schema (contract + `models/`) can drift.
  Mitigated by the mirror rule, the schema-seam doc trigger, and the
  autogenerate drift check.

### Neutral
- No ORM and no new dependencies; the JSONB columns accept Python dicts
  directly, removing hand-rolled `_jsonb` serialization.

## Alternatives considered

- **ORM (SQLAlchemy ORM / SQLModel):** rejected — the app is a data pipeline
  over a contract-first schema (ADR-0004); ORM mapping adds a third
  representation and lock-in against principle 7.
- **Stay on raw `text()`:** rejected — untyped parameters, uncomposable
  queries, and no path to the composite-index pagination work.
- **Generate `models/` from migrations at build time:** rejected for now —
  a code-generation step the project does not need yet; the mirror rule plus
  CI is the cheaper control.

## References

- ADR-0004 (schema single source of truth)
- `docs/schema.md` (schema contract)
- `ARCHITECTURE.md` §5 (layering, import-linter contracts in `pyproject.toml`)
