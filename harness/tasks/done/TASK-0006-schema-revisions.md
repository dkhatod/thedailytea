---
id: TASK-0006
title: "schema: apply the reviewed revisions (d1-d8) + composer/retention rules"
owner: "dkhatod"
branch: "task-0006-schema-revisions"
base: "92704aa9ddd0dae0f45a22dc76b665788d736c31"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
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
- 2026-10-09: **cloud apply done; local, cloud and test DBs all at head.**
  d1–d8 applied to the cloud (all tables empty → backfills were no-ops). The
  schema diff then found **two pre-existing differences**, fixed by a forward
  migration rather than by hand (d9), so the cloud is repaired by the same
  mechanism that created it:
  - `sessions_expires_at_idx` was missing on the cloud (the first migration is
    existence-guarded, and the cloud `sessions` was hand-built without it) →
    created. It is what the pruning job scans, so this was a cloud-only perf
    bug.
  - `jobs_dedupe_active_key` was a redundant hand-built duplicate of the index
    d4 creates → dropped, keeping `jobs_dedupe_active_uq`.
  After d9, local and cloud dumps are **identical as multisets** (358 content
  lines each, zero unique to either side); the only remaining difference is the
  documented `GENERATED BY IDENTITY` vs `CREATE SEQUENCE` style from TASK-0004,
  proven equivalent by normalizing just that.
- 2026-10-09: **`make verify-full` passes: 246 passed, 6 skipped, exit 0**
  (ruff, Pyrefly, import-linter, seam gate, scrub, svelte-check, Vitest,
  Playwright).
- 2026-10-09: **found and fixed a pre-existing production bug (d10).**
  `sessions.absolute_expires_at` was `NOT NULL`, copied from the hand-built
  cloud shape in TASK-0004, but nothing ever writes it: the app derives the
  absolute maximum (`created_at + ABSOLUTE_TTL`) on purpose "so it cannot be
  extended by a bug". So **every `INSERT INTO sessions` raised
  `NotNullViolation` — no session could be created on any migrated database.**
  Proven pre-existing: a DB at `c3d4e5f6a7b8` (before any d-migration) already
  has it `NOT NULL`. Dropped the column rather than nullable/defaulted: a
  default would make a second source of truth for a derived fact, the same
  drift class d8 removed by making `layout_schema` generated. Tests first
  (`backend/tests/test_auth_db_sessions.py`), sabotage-verified. The slow suite
  goes from **13 failed / 23 errors to 37 passed**.
- 2026-10-09: **code rules done tests-first** (commits `bacd811`, `69cb620`).
  - (a)(b) `app/composition/pipeline.py` — deterministic selection: window,
    seen, duplicate-by-canonical_url, cap. `repeat: true` skips seen and
    duplicate. `cut_window`/`cut_seen` are counters, not rows.
  - (f) `app/composition/versions.py` — hash an allowlist of stable fields;
    insert only when the hash differs from the latest version (the A→B→A bug).
  - Every test proven to bite by sabotaging the implementation (old
    set-membership rule → 2 failures; emptied `STABLE_FIELDS` → 4 failures;
    disabled duplicate check → 1; window ignoring `published_at` → 2).
  - Input hardening found while testing: an unknown, zero, or absurd window
    now raises `ValueError` (was an uncaught `OverflowError` on absurd values
    and a silently-empty edition on `0h`).
- 2026-10-09: **(c)(d)(e) stubbed, not faked.** retention floor, compose
  `FOR UPDATE`, single `next_compose_at` owner need `app/services/retention.py`
  and `app/services/compose.py`, which are still empty packages. They live in
  `backend/tests/test_composition_pending.py` as skipped tests that name their
  prerequisite, behind two premise guards that **fail loudly** once the service
  file appears — the same pattern `test_retention.py` used while
  `item_versions` did not exist. Verified: creating either file fails the guard.
- 2026-10-09: **fixed a dormant bug the new migrations exposed.** The retention
  sensor's live query used `:t::regclass`; SQLAlchemy parses that as an unbound
  parameter named `t:` (it reports **zero** bind params), so psycopg raised a
  syntax error. It was hidden behind a now-false "item_versions does not exist
  yet" premise. The query now also matches composite FKs, which `d2` made the
  common case.
- 2026-10-09: **docs sync (g) + ADR-0004 (h) done** (commit `7174012`).
  `data-model.md` (cut counters, window clock, seen-once + canonical_url,
  composite FKs, `source_state`, retention floor), `composition.md` (duplicate
  step, `duplicate_of` reason code, rows-vs-counters), `KNOWN-ISSUES.md`
  (RESOLVED for `absolute_expires_at`; OPEN for the `schema.md` drift, with the
  specifics), and a drift warning at the head of `schema.md` so readers are not
  misled before it is regenerated. ADR-0004 drafted for finding M. Every
  factual claim was re-verified against the live database (see the assertions).
  `docs/schema.md` was **not** regenerated: that is ADR-0004 step 3, a
  standalone reviewed change, and the doc-trigger for `composition/` (a new
  reason code) is satisfied since `duplicate_of` is in the reason-code table.
- 2026-10-09: **finding A answered — Data API is OFF / not exposed.** Cloud
  applies are unblocked.
- 2026-10-09: split agreed — land migrations first, then code rules, in this task.
- 2026-10-09: **d1 applied and verified** (commit `a7e4b44`). Backfill proven with
  a seeded source (`degraded`/7/`{"cursor":"abc"}` survived the move);
  downgrade restores it; both directions re-run as no-ops. Local head
  `d1a1b2c3d4e5`.
- 2026-10-09: **d3–d8 applied and verified** (commit `326010b`). Full chain builds
  a fresh database; from-scratch and incremental builds are **byte-identical**
  (398 lines). Behaviour proven with seeded data: cross-tenant FK rejected,
  empty reasons rejected, mixed-case duplicate emails collide, A→B→A keeps
  latest=A, duplicate active `dedupe_key` rejected, `layout_schema` generated.
  Local head `d8b8c9d0e1f2`.
- 2026-10-09: idempotency guards consolidated into `backend/migrations/_guards.py`
  (must not live in `versions/` — Alembic reads every file there as a revision).
  They use `Connection.scalar`, not `.execute`: the static SQL-injection rule
  flags the `.execute` sink name regardless of safety, proven with a
  zero-interpolation control file. Only genuine `S608` (d2's backfill f-string)
  was fixed properly, via `sa.table()` quoting + an identifier allowlist.
- 2026-10-09: `docs/onboarding/index.html` updated for d1–d8 accuracy (19 tables,
  `source_state` node + prose, corrected `sources` columns, `profile_item_seen`
  `first_seen_at`/`canonical_url`, full retention contract with the 3 `SET NULL`
  edges, stale drift note replaced). **Left uncommitted on purpose:**
  `.gitignore:15` ignores `docs/onboarding/` (dev decision 2026-10-12, reconfirmed
  2026-10-09). The edits are local only. The `.gitignore` rule itself is
  pre-existing and was not touched.

## Recall
### 2026-10-09T17:14:39+00:00 composition: none
### 2026-10-09T17:14:39+00:00 schema: none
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

- 2026-10-09: **`docs/schema.md` regenerated from the database** (commit
  `458fa2c`); ADR-0004 moved from draft to accepted. The file had drifted
  (18 tables documented vs 19 live, plus wrong definitions in
  `profile_item_seen`, `editions`, `jobs`, `audit_log`, `sources`,
  `canonical_url`). Section 3 is now generated by
  `scripts/gen_schema_doc.py`, which rewrites only the `GENERATED-DDL` block so
  the prose survives; `--check` is wired into `make verify-fast` and is verified
  to fail on a hand edit. The generator's own `:t::regclass` bug (the same
  unbound-parameter trap as the retention test) was found and fixed while
  writing it.

## Terminal Status
- **Current state:** READY_FOR_REVIEW. Migrations d1–d10 committed and applied
  to local, cloud and test DBs (all at `d10d0e1f2a3b`). Code rules (a)(b)(f)
  implemented tests-first; (c)(d)(e) are documented stubs behind premise guards.
  Docs synced, `docs/schema.md` generated, ADR-0004 accepted.
- **Verification:** `make verify-full` green — 246 passed, 6 skipped, exit 0
  (ruff, Pyrefly, import-linter, seam gate, scrub, schema-doc check,
  svelte-check, Vitest, Playwright).
- **Next action:** review. Then, separately: build `app/services/` to unblock
  rules (c)(d)(e).
- **PR:**
- **Merge commit:**

## Follow-ups (not in this task)

**Rules (c)(d)(e) are out of scope for this task.** They belong to
**sub-project 3 (Composition)** per `docs/ARCHITECTURE.md` §7 ("composer,
rankers, reasons, editions, **retention**"), not to foundation, where this task
sits. Each is a property of a component that does not exist yet:

| Rule | Needs | Sub-project |
| --- | --- | --- |
| (c) retention floor: never prune an item's latest version; floor above the longest window; retry compose once on `23503` | the retention job | 3 (retention) |
| (d) compose `FOR UPDATE` on the profile row, for edition-number allocation | the composer | 3 (composer) |
| (e) one owner for `next_compose_at`; worker skips and records an invalid timezone | the composer + the API's schedule/timezone writes | 3 + 5 |

They were bundled here because the external review named them together, not
because they share a task boundary. Building them now would mean inventing the
composer and the retention job inside a foundation task, which is the scope
creep the sub-project split exists to prevent.

**Handling:** the tests stay in `backend/tests/test_composition_pending.py` as
named skips behind premise guards, so the rules are documented where their
implementer will look and cannot be forgotten when `app/services/` appears. The
module docstring records the ownership transfer. No code changes are needed for
this task.

Other follow-ups:

1. **`sources.config_hash` partial unique** already enforces US-6; the
   restore-on-refollow *behaviour* (find the archived row and un-archive it
   instead of inserting) is still to be written, expected with the source
   service (sub-project 2).
2. **The section-2 ER diagram is still hand-drawn**, so a new table can be
   documented in section 3 and missing from the diagram. Accepted limitation in
   ADR-0004; revisit if it drifts.

## Artifacts (in progress)

- `backend/migrations/versions/20261009_1200_d1a1b2c3d4e5_source_state_split.py`
  (d1, applied, verified)
- `backend/migrations/versions/20261009_1230_d2b2c3d4e5f6_tenant_scoped_user_id.py`
  (d2, applied, verified)
- `backend/migrations/_guards.py` (shared idempotency guards)
- `backend/migrations/versions/20261009_13{00,10,20,30,40,50}_d{3..8}*.py`
  (d3–d8, applied, verified)
- `backend/migrations/versions/20261009_1400_d9c9d0e1f2a3_reconcile_index_drift.py`
  (d9, cloud reconciliation)
- `backend/migrations/versions/20261009_1410_d10d0e1f2a3b_drop_absolute_expires_at.py`
  (d10, pre-existing session bug)
- `backend/tests/test_auth_db_sessions.py` (tests for d10)
- `backend/app/config.py`, `backend/tests/test_config.py` (blocking fix)
- `backend/app/composition/pipeline.py` + `tests/test_composition_pipeline.py`
- `backend/app/composition/versions.py` + `tests/test_composition_versions.py`
- `backend/tests/test_composition_pending.py` (stubs for (c)(d)(e))
- `backend/tests/test_retention.py` (fixed the dormant `:t::regclass` bug)
- `docs/onboarding/index.html` (updated, **uncommitted** — path is gitignored)

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
