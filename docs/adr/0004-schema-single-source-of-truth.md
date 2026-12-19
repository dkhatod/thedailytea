# ADR-0004: The database schema has one source of truth

> **Implementation notice (2026-12-12):** The migration chain defines the schema. CI does not currently run `alembic check` or the [catalog comparison](../schema.md). A skipped comparison can return zero. Partial ORM models do not establish parity.

- **Status:** accepted 2026-10-09; implemented in the same task (TASK-0006)
- **Date:** 2026-10-09
- **Supersedes:** nothing
- **Related:** ADR-0003 (schema ownership, scoping, dedupe); TASK-0004
  (baseline migration); TASK-0005 (external schema review, finding M)

## Context

The schema reached its current state through three paths that were never
reconciled:

1. **Hand-built cloud tables.** The shared Supabase box was built by hand from
   `docs/schema.md`, before the migrations covered the pipeline tables.
2. **Migrations.** TASK-0004 baselined those tables (`c3d4e5f6a7b8`), mirroring
   a dump of the hand-built shape.
3. **A hand-maintained document.** `docs/schema.md` was written alongside, and
   edited by hand since.

Each path has produced drift, and each drift cost real work to find:

- **Structure.** TASK-0004 found the local database missing 16 of 19 tables,
  cloud `sessions` missing `absolute_expires_at`/`revoked_at`, and cloud
  `worker_heartbeat` in a shape the app never wrote.
- **Indexes.** Applying the review's migrations exposed two more: the cloud was
  missing `sessions_expires_at_idx` (so pruning seq-scanned there), and carried
  a redundant hand-built duplicate, `jobs_dedupe_active_key` (fixed by `d9`).
- **A correct-looking but unusable column.** `sessions.absolute_expires_at` was
  `NOT NULL` because it was copied from the hand-built shape, while nothing in
  the application ever wrote it. Every session insert failed (fixed by `d10`,
  `docs/KNOWN-ISSUES.md`).
- **Prose.** `docs/schema.md` disagreed with the live schema in at least seven
  places, and its table count was wrong (18 documented vs 19 live). It is now
  generated. See `docs/KNOWN-ISSUES.md` (resolved entry).

The common factor is not carelessness. It is that **nothing compared the three
artifacts to each other**, so each one could be individually reasonable and
mutually wrong.

## Decision

1. **The database is built only through Alembic.** The cloud box is not
   hand-edited. A schema change that is not a migration does not exist.

2. **The migrations are the source of truth for structure.** A dump of a
   database is an observation, not a specification. When a migration is
   generated from a dump, it inherits that database's mistakes
   (`absolute_expires_at` is the worked example), so a dump-derived migration is
   reviewed against the design, not merged on the strength of "this is what the
   server has".

3. **CI compares the migrations to reality.** `alembic check` covers model
   drift; a schema diff covers everything else. The check fails when a database
   built from the migrations differs from a database at the same revision, and
   when the two disagree on indexes or constraints.

4. **`docs/schema.md` is generated, not maintained.** It is produced from the
   database at a known revision and committed. Hand edits are overwritten.
   `docs/data-model.md` keeps its current role: it is the only hand-written
   schema document, and it states intent and rationale rather than DDL.

## Consequences

**Good.**

- The three artifacts cannot drift apart silently, because two of them are
  generated and the third is checked.
- A migration is reviewable against the design, which is what would have caught
  `absolute_expires_at` before it reached production.
- Following a schema change becomes mechanical: write the migration, regenerate
  the file, let CI compare.

**Costs and risks.**

- **A generated `schema.md` loses any prose written inside the DDL.** Solved
  here by only generating the block between markers: the per-section
  introductions and the surrounding sections stay hand-written. Commentary that
  previously sat as inline SQL comments moved into those introductions.
- **A schema diff in CI needs a database.** It costs CI time and a Postgres
  service, which the project already runs for the `slow` suite, so the marginal
  cost is small. Without a database the check skips rather than fails.
- **`alembic check` needs ORM models.** `backend/app/models/` is intentionally
  empty until the models land, so this half of the check is a no-op today and
  becomes real later. The generator and its `--check` gate do not depend on it.
- **The ER diagram is not generated.** Section 2 remains hand-drawn, so a new
  table can be documented in section 3 and missing from the diagram. Accepted
  for now; revisit if the diagram drifts.

## Rejected alternatives

- **Keep `schema.md` hand-maintained and add a review step.** This is the
  current practice, and the drift accumulated anyway. A step that depends on a
  reviewer noticing is not a check.
- **Drop `docs/schema.md` and point readers at the migrations.** The migrations
  are the truth, but they are spread over twelve files and written in Alembic's
  imperative style; they are a poor read for a newcomer. A generated file keeps
  the readable single-page view without the drift.
- **Generate the migrations from the models (`autogenerate`) and treat the
  models as truth.** Deferred rather than rejected: `backend/app/models/` is
  empty by design until the ORM lands. Once it does, the models become a fourth
  artifact to reconcile, and this ADR should be revisited. The guards in the
  existing migrations (existence checks, data backfills) are not expressible in
  autogenerate output, so hand-written migrations are expected to remain for
  anything non-trivial.
- **Enforce drift detection with a pre-commit hook instead of CI.** A hook is
  advisory by construction (`--no-verify`), and the seam gate's precedent in
  this repo is that the hard gate lives in CI.

## Implementation

**Steps 1 and 3 are done** (2026-10-09, TASK-0006). Steps 2 and 4 were the
plan; step 2 turned out to be part of step 3.

1. **The check: done, and manual.** `scripts/gen_schema_doc.py --check` exits 1 when the file
   is stale; `make schema-doc ARGS=--check` runs it. **No CI step runs it** (measured
   2026-12-14: `git grep gen_schema_doc -- Makefile .github` finds the target and no workflow),
   so a stale `docs/schema.md` passes every green gate; `docs/schema.md` says so in its own
   header. It exits 0 with a note when no
   database is reachable, so a contributor without one sees a skip rather than a
   failure, matching the `slow` suite's rule. Verified to fail on a hand edit.
2. **Generator: done** (as part of step 3). `scripts/gen_schema_doc.py` reads
   the live schema through SQLAlchemy and rewrites only the text between the
   `GENERATED-DDL` markers. Prose is preserved by construction: sections 1, 2, 4
   and 5, plus each section-3 introduction, are outside the markers.
3. **Regenerated `docs/schema.md`: done.** The file now documents all 19 tables
   (it said 18), with the corrected definitions listed above.
4. **Revisit once `backend/app/models/` exists**, to fold `alembic check` in.
   Still open: the ORM models are intentionally deferred.

### What the generator does not do

- **It does not replace the migrations.** It documents whatever database it is
  pointed at, so pointing it at a drifted database documents the drift. The
  migrations remain the executable truth, and the `--check` gate is what keeps
  the two aligned.
- **It does not render exact `pg_dump` spelling.** Types are normalized for
  readability (`TIMESTAMPTZ`, `TEXT`). The doc is for humans; the migrations are
  for the server.
- **It does not cover the ER diagram** (section 2). That is still hand-drawn.
  A table added without a diagram entry is a documentation gap the gate will not
  catch, which is an accepted limitation for now.
