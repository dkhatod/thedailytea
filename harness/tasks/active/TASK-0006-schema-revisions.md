---
id: TASK-0006
title: "schema: apply the reviewed revisions (d1-d8) + composer/retention rules"
owner: ""
branch: "task-0006-schema-revisions"
base: "92704aa9ddd0dae0f45a22dc76b665788d736c31"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "foundation"
depends_on: ["TASK-0005"]
created: "2026-10-09"
updated: "2026-10-09"
---

## Goal

Apply the revisions accepted in the TASK-0005 external review (triage table in
TASK-0005 §5A, revised DDL in §6) as migrations `d1`–`d8` on top of
`c3d4e5f6a7b8`, plus the application rules the DDL depends on. Done means:

1. Local `dailytea`, cloud Supabase, and `dailytea_test` all reach the new
   Alembic head with `public` schemas identical to each other (column-level
   diff empty).
2. `make verify-fast` passes.
3. The code-level rules are implemented and tested: composer seen/duplicate
   logic (d3), retention floor + latest-version protection (D), compose
   `FOR UPDATE` (E), single `next_compose_at` owner (L).
4. `docs/data-model.md`, `docs/composition.md`, `docs/schema.md` and
   `docs/KNOWN-ISSUES.md` describe the new shape; `docs/schema.md` is
   regenerated from the database, not hand-edited (finding M).

**Blocked on the user first:** finding A — confirm the Supabase Data API does
not expose `public` on the shared box. If it does, the hardening decision
(Supabase-only script vs. schema move) changes whether d1–d8 ship in `public`.
Do not apply d1–d8 to the cloud until A is answered.

## Non-goals

- No new features. Every change here is a review finding already accepted.
- No `uuidv7()` (finding N — deferred, PG17 target).
- No removal of the reserved `allow_external_processing` / `catalog_ref`
  columns (finding I — rejected in TASK-0005 §5A).
- No Supabase-managed schemas (`auth`, `storage`, `realtime`).
- No RLS policies in the core migrations (portability — principle 5). If A
  comes back "exposed", the hardening lands as a separate Supabase-only script.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

### Migrations

One file per step, each existence-guarded in the style of `a1b2c3d4e5f6` /
`c3d4e5f6a7b8`, so they are no-ops on already-correct DBs.

- `d1` ownership split — create `source_state`; move `health`,
   `consecutive_failures`, `next_fetch_at`, `state` off `sources`; backfill in
   the same transaction; `source_state_due_idx`. `consecutive_failures` is
   authoritative, `health` is derived.
- `d2` tenant scoping — `user_id` on 8 tables via **composite FKs**
   (`profile_sources`, `edition_cuts`, `source_runs` NOT NULL; `jobs` nullable)
   plus the `(id, user_id)` unique keys the composite FKs need. Backfill by
   join, then `NOT NULL`. Note the accepted asymmetry:
   `edition_cuts.item_version_id` keeps a plain `SET NULL` FK (§6 comment).
- `d3` `canonical_url` — nullable on `item_versions`, copied into
   `profile_item_seen` at write time, indexes with `WHERE … IS NOT NULL`.
- `d4` queue — `jobs.user_id`, `jobs.result jsonb`, active dedupe unique index.
- `d5` content-hash fix (finding B) — drop `UNIQUE(item_id, content_hash)`.
- `d6` cheap DB guards — reasons CHECK on `edition_items`/`edition_cuts`;
   alias slug CHECK; `lower(email)` unique (drop `users_email_key`); invites
   pairing CHECK; `source_runs` `running` + finished consistency;
   `sources` config_hash partial unique; `editions.cut_window_count` /
   `cut_seen_count`.
- `d7` index audit — 2 drops, 1 tightening, 5 adds (keep
   `editions_profile_date_idx`). Includes the FK indexes without which the
   RESTRICT/SET NULL checks seq-scan.
- `d8` `profiles.layout_schema` becomes a generated column.

### Code

The rules the DDL references. Each needs a test.

- (a) Composer: duplicate check by `(profile_id, item)` **and** canonical URL;
   `repeat: true` sections skip it; `duplicate_of` cut reason; write cut rows
   only for unseen in-window exclusions (`cut_cap`,
   `cut_claimed_by_section`, `duplicate_of`) and increment the counters.
- (b) Window clock = `coalesce(published_at, items.created_at)`.
- (c) Retention (D): never prune an item's latest version; prune floor above the
    longest allowed window + margin; compose retries once on `23503`.
- (d) Compose (E): `SELECT … FROM profiles WHERE id = $1 FOR UPDATE` at start;
    serializes composes per paper and the edition-number allocation.
- (e) `next_compose_at` (L): one function owns the computation (schedule change
    and composer both call it); worker skips and records invalid timezones.
- (f) Versions (B): insert only when the hash differs from the latest; hash over
    plugin-declared stable fields.

### Docs

- (g) `docs/schema.md` regenerated from the DB; the `profile_item_seen` §3.4
    discrepancy (TASK-0004 note) resolved. `docs/data-model.md` (retention
    floor, window clock, "never updated" exceptions, cut-write rule,
    `profile_item_seen` = "shown in a stored edition" not "read"),
    `docs/composition.md` (duplicate/repeat rules), `docs/KNOWN-ISSUES.md`.
- (h) Finding M process: an ADR (0004) for "cloud DB only via Alembic; CI schema
    diff; schema.md generated". Draft it, do not merge without review (gated).

## Progress
- 2026-10-09: task scaffolded from TASK-0005 §5A/§6.
- 2026-10-09: **finding A answered — Data API is OFF / not exposed.** Cloud
  applies are unblocked.
- 2026-10-09: split agreed — land migrations first, then code rules, in this task.
- 2026-10-09: **d1 applied and verified** (commit `a7e4b44`). Backfill proven with
  a seeded source (`degraded`/7/`{"cursor":"abc"}` survived the move);
  downgrade restores it; both directions re-run as no-ops. Local head
  `d1a1b2c3d4e5`.
- 2026-10-09: **d2 applied and verified** (commit `c7991b0`). 11 composite FKs,
  every parent unique `(id, user_id)`, the 11 superseded single-column FKs
  dropped, and the 3 documented SET NULL exceptions kept. Proven with seeded
  data: Alice's profile linked to Bob's source is **rejected by the database**
  (`profile_sources_source_id_user_fkey`); the same-tenant link succeeds;
  downgrade restores the old FKs and preserves rows. Local head `d2b2c3d4e5f6`.
  `make verify-fast` green after each of d1 and d2 (174 tests).

## Recall
<!-- `harness recall --domain D --for TASK-NNNN` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/migrations/versions/*_d1_*.py` … `*_d8_*.py` (8 files)
- `docs/adr/0004-schema-as-migration-output.md`
- TASK-0005 §5A (triage) and §6 (revised DDL); `docs/adr/0003` (revisions)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: criterion_met
  criterion: local / cloud / test DBs share one schema at the new head
  evidence: <column-level diff output, empty>
- kind: gate_passed
  gate: make verify-fast
  result: pending
- kind: criterion_met
  criterion: composer seen/duplicate rules (d3) tested
  evidence: <test file + run>

## Blockers
- **Finding A resolved 2026-10-09:** Data API is OFF / not exposed. No schema
  move or grants work is needed; the core migrations stay in `public`.

## Terminal Status
- **Current state:** IN_PROGRESS — d1, d2 landed and verified; d3–d8 next
- **Next action:** d3 (canonical_url), then d4–d8, then the code rules
- **PR:**
- **Merge commit:**

## Artifacts (in progress)

- `backend/migrations/versions/20261009_1200_d1a1b2c3d4e5_source_state_split.py`
  (d1, applied, verified)
- `backend/migrations/versions/20261009_1230_d2b2c3d4e5f6_tenant_scoped_user_id.py`
  (d2, applied, verified)
- `backend/app/config.py`, `backend/tests/test_config.py` (blocking fix)

## Verification

``` bash
make verify-fast
```
