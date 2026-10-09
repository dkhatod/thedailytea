# ADR-0005: One baseline, and the long-term schema fixes

- **Status:** accepted 2026-10-12
- **Date:** 2026-10-12
- **Deciders:** dkhatod (squash, `profile_item_seen` policy, version stamps)
- **Related:** ADR-0003 (superseded in part), ADR-0004 (schema has one source
  of truth), TASK-DK0002, docs/data-model.md, docs/schema.md

## Context

The schema reached `d10d0e1f2a3b` through 13 migrations. Most were fixups of an
earlier hand-built cloud schema: `c3d4e5f6a7b8` mirrored a `pg_dump`, `d9`
reconciled index drift, `d10` fixed a bug the dump had copied in
(`sessions.absolute_expires_at`). ADR-0003 and ADR-0004 already hold the
reasoning, so the chain itself had become archaeology.

A second, long-term review of the final shape found two classes of problem:

- **A correctness gap.** Account deletion was impossible for any user who had
  created or redeemed an invite. Both `invites` foreign keys were `RESTRICT`,
  and `invites` sits outside the "one scoped `DELETE` per table" plan.
- **Reserved-but-unfinished seams.** Derived values (`canonical_url`,
  `content_hash`, `schedule`) had no stored version; three retention edges kept
  a single-column FK because a composite `ON DELETE SET NULL` was believed
  impossible; `updated_at` had no writer; and five append-only tables had no
  lifecycle policy.

Everything was still malleable: both live databases were empty (0 rows in all
20 domain tables).

## Decision

We will squash the chain into one baseline and fold the review fixes into it.

1. **One baseline.** `a1b2c3d4e5f6`..`d10d0e1f2a3b` become a single revision.
   The only supported input is an empty database, so the new baseline needs no
   existence guards. ADR-0004 still holds: the database is built only through
   Alembic.
2. **F1 — `invites` uses `SET NULL`.** `created_by` and `used_by` become
   nullable with `ON DELETE SET NULL`. The pairing CHECK becomes one-directional
   (`used_by` set requires `used_at`), because the only path to
   `used_by IS NULL` with `used_at` set is a deleted user. `used_at` is the
   durable "was used" record.
3. **F2 — every retention edge is composite.**
   `ON DELETE SET NULL (column_list)` (PostgreSQL 15+) lets a composite FK null
   only the pointer and keep `user_id`. Applied to
   `edition_cuts.item_version_id`, `edition_cuts.source_id` and
   `profile_item_seen.first_edition_id`. The cross-tenant link is now a
   foreign-key violation on every edge, with no scoping-test exception.
4. **F3 — every append-only table has a stated retention policy.** The matrix
   lives in `docs/data-model.md`. `profile_item_seen` stays keep-forever by
   default; a prune is opt-in insurance, because the seen check runs after the
   window filter and the table stays small at self-host scale.
5. **F4 — `sources` config-hash uniqueness is total.** The
   `WHERE archived_at IS NULL` predicate let two archived rows share a hash, so
   restore-on-refollow had no deterministic row. Unfollow is archive; refollow
   un-archives.
6. **F5 — derived values carry their version.** `item_versions` gains
   `canonical_url_version` and `content_hash_version`; `profile_item_seen`
   gains `canonical_url_version`; `profiles` gains a generated
   `schedule_schema`. A normalization change is now a backfill with a known
   scope.
7. **F6 — `updated_at` is maintained by a trigger.** One
   `set_updated_at()` function on the six mutable tables. A repository cannot
   forget it.
8. **F7 and F8 — two code invariants become database rules.**
   `UNIQUE (edition_id, item_version_id)` on `edition_items`; a JSONPath CHECK
   on the `reasons` shape (`{kind, code, params}`).
9. **F9 — `source_state` is the documented tenancy exception.** Worker-owned,
   reached only through `source_id`, no `user_id`.

## Consequences

### Positive

- The migration chain matches the design instead of recording its history.
  ADR-0003/0004 carry the reasoning, so nothing is lost.
- Account deletion works for every user.
- "Composite FKs make a cross-tenant link impossible" is now literally true,
  with no exception to remember.
- A normalization or hashing change is a scoped backfill, not an implicit
  invalidation of every stored row.
- The transparency invariant ("why am I here?") is a row property, not a code
  promise.

### Negative

- The remote Supabase database is at `d10d0e1f2a3b`, a revision that no longer
  exists. It must be reset (it is empty) before the next cloud apply.
- Deployments that have already migrated cannot `alembic upgrade`; they must be
  reset. Acceptable only because no database held data.
- Column order changes for a few tables (`editions`, `item_versions`,
  `profiles`). Cosmetic; the generated `docs/schema.md` is the current view.

### Neutral

- The `reasons` CHECK is a JSONPath expression. It rejects every malformed
  shape tested, but it is deliberately shallow: it checks presence and type of
  `kind`, `code` and `params`, not the allowlisted values of `code`.
- The retention matrix states policy; the retention job (sub-project 3)
  implements it.

## Alternatives considered

- **Add corrective migrations `d11`+.**
  Preserves history, but keeps 16 files for a schema that was never shipped.
  The chain's value is the ADRs, and they are kept.
- **Squash only the fixups (`d9`, `d10`).** Leaves the ownership and scoping
  migrations in place, which still encode superseded details (the SET NULL
  asymmetry, the partial config-hash index).
- **Make `sources_config_hash` uniqueness partial on both states.** Not
  expressible as one index; two partial indexes invite a race.
- **Prune `profile_item_seen` by default.** Rejected: at self-host scale the
  table is small, and a wrongly pruned row makes a re-emitted article appear
  once more. Insurance, not default.
- **Keep `source_state.user_id` for uniformity.** Rejected: it would duplicate a
  fact the join already implies and add a column no query uses.

## References

- `docs/data-model.md` (Invariants, retention matrix)
- `docs/schema.md` section 3 (generated from the new head)
- ADR-0003 (revised), ADR-0004 (unchanged)
- `backend/tests/test_schema_invariants.py` (F1, F2, F4-F8)
