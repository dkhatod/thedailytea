---
id: TASK-DK0167
title: "Check the job lifecycle as a transition table"
owner: "Dhruv Khatod"
branch: ""
base: "0c3ea9af7f69a51b6c846eb7f7df79c895371990"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "editions"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0164"]        # DK0164 must merge first; the tree is dirty with it
created: "2026-11-07"
updated: "2026-11-07"
---

## Goal

The job lifecycle is the only real state machine in the backend, and it is
enforced by five SQL string literals in five files. Done means:

1. The five states and every legal transition are declared **once**, in one
   table, and every write goes through one `move()` helper. A transition not in
   the table raises.
2. The two retry paths agree. Today `finish_job` sends a job to terminal
   `failed` (never retried) while `reap_stale_running` re-queues and only then
   consults `attempts >= max_attempts` — and `claim_next`
   (`backend/app/services/jobs.py:184`) does not check `attempts` at all, while
   `max_attempts` is referenced nowhere in `backend/app` except as a column
   default. One policy, one place.
3. `editions.status` has no unreachable value. The CHECK allows
   `('ready','partial')`
   (`backend/migrations/versions/20261012_1200_0001_initial_schema.py:575`) and
   `backend/app/repositories/editions.py:291` writes only `"ready"`; nothing
   reads `"partial"`. The column must either gain a writer or lose the value.
4. The source-health threshold is a named constant, not `+ 1 >= 3` inside a SQL
   string (`backend/app/repositories/sources.py:449`).

## Non-goals

- No change to the composition pipeline, the walker, or reason codes.
- No change to the `editions` immutability invariant; this touches the `status`
  CHECK only, never an `UPDATE` of an existing edition.
- No new job kind, no new column, no change to `dedupe_key` semantics.
- No change to the fetch, plugin or retention layers.
- The prepare scene's rendering of a failed job → TASK-DK0166.

## Definition

Owner approved draft ADR-0055 and the job-lifecycle implementation for review,
plus planning the separate Substack conversion. This approval does not authorize
running the conversion without its specific plan and separate approval.
Owner chose to derive more SQL from declared lifecycle transitions, retain the
source-health threshold cleanup in DK0167 without changing its behavior, and
skip paid posts by default for converted Substack sources. Preserve partial-index
eligibility and verify the query plans when deriving predicates. Owner requested
cloud database conversion after verification, and approved an isolated DK0167
snapshot because the shared worktree is changing. Application deployment is
deferred: the owner chose database only until an application target is known.

Owner decisions (2026-11-07): proceed in the current worktree before
TASK-DK0164 merges, without changing composition. Classify reported failures:
retry known transient failures and keep permanent and unclassified failures
terminal; investigate and confirm any transient categories. Owner approved a
fail-closed migration removing `editions.status = 'partial'`: refuse existing
partial rows without rewriting immutable editions, preserve the API field and
composition behavior, test upgrade/downgrade, regenerate schema documentation,
and draft an ADR. The notebook and DK0164 work
in this tree belong to other ongoing work and must not be disturbed.

Owner approved implementation against the production bar: atomic state and
ownership checks, safe recovery and exhaustion, PostgreSQL concurrency proof,
user scoping, safe observability, and honest delivery guarantees. Keep
composition unchanged. Do not claim exactly-once execution without proof.

- **Beyond the ask:** make the table the source of truth and derive the SQL from
  it, rather than adding a Python table beside SQL that keeps its own literals.
  `claim_next` selects `WHERE state IN (:claimable)` from the table;
  `reap_stale_running` names its source state and its two destinations from the
  table. Then a new state is one edit, and a missing SQL branch is a test
  failure instead of a silent gap.
- **Raw material:** the `jobs.py` module docstring (`:1–21`), which already
  states the intended rules one at a time — that prose is the contract to
  encode, not a summary of it; the migration's `jobs_state_check` (`:798`) and
  its three partial indexes (`:815–835`); every consumer that re-derives the
  set: `jobs.py:58`, `jobs.py:117`, `api/v1/editions.py:205`,
  `services/onboarding.py:106`, `worker.py:207`; `docs/schema.md` and
  `docs/job-failure-observability-design.md`.
- **Method and tools:** failing tests first; a `CHECK` test run against a
  **migration-built** database, never a `create_all` one; an exhaustive pair
  test over the table; an Alembic migration for `editions.status` followed by
  `scripts/gen_schema_doc.py`; `make verify-fast`, then `--full` because a
  migration and a schema CHECK are in scope.
- **Independent proof:** (a) the pair test enumerates all 25 (from, to)
  combinations and asserts each outside the table raises — not a happy path;
  (b) a live-database test proves a `failed` job cannot be claimed and a job at
  `max_attempts` cannot be re-queued; (c) `git grep` for a hard-coded state
  literal under `backend/app` returns only the declaration site. That last claim
  is checkable without trusting the agent.
- **Rewritten ask:** declare the `jobs` state set and its legal transitions once
  as a table; route `claim_next`, `finish_job` and `reap_stale_running` through
  one `move()` that raises on an undeclared edge; reconcile the two retry
  policies so a clean failure and a dead worker share one `max_attempts` rule.
  Then remove or justify `editions.status = 'partial'`, and name the source-health
  failure threshold.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

Follow-up after owner review: derive lifecycle SQL from the declared graph without
losing the fixed-predicate partial-index plan; write failing integration and
query-plan tests first. Name the source-health threshold of three without
changing behavior. Test and gate the final revision; do not reuse the earlier
full-gate result after further code changes.

Substack conversion is a separate operation: refresh candidate and collision
preflight, check plugin configuration compatibility and active workers, create
and verify a protected backup and test a restore, then review a transactional,
auditable conversion that records exactly which sources changed. Reject
collisions rather than silently merging. Preserve source identity, configuration,
tags and item history. Converted sources skip paid posts by default. Test
rollback against the recorded set and refuse unsafe conflicts. Obtain explicit
approval of the finished plan before any cloud conversion, then perform
postflight checks without logging source secrets or content.

Proceed in the current shared worktree with owner approval; keep DK0164 and
notebook changes separate in evidence and review. Before implementation,
check the existing queue consumers and side effects; use atomic database
operations and claim-specific fencing where needed. Do not introduce automatic
retries for failure categories that cannot be classified reliably. Investigate
edition status and request owner sign-off before any schema change.

1. Read the `jobs.py` docstring rules and the five consumer call sites; write
   the transition table as a reviewable dict before touching SQL.
2. Failing tests: the 25-pair test over the table, and a live-DB test proving a
   `failed` job is not claimable and an at-limit job is not re-queued.
3. Route `claim_next`, `finish_job`, `reap_stale_running` and the two dedupe
   queries through the table. Reconcile `max_attempts` into one rule.
4. **Owner sign-off required before this step:** decide `editions.status` —
   delete `'partial'` (recommended; needs a migration and `gen_schema_doc.py`)
   or give it a writer from the existing `cut.params["partial"]` data. This is a
   schema decision; ask, do not guess.
5. Name the source-health threshold constant; keep the declared four-state CHECK.
6. `make verify-fast`, then `make verify-full` (migration in scope).

## Reconciliation plan (owner approved for local implementation)

Owner selected planning a source conversion, with fresh preflight and explicit
approval before cloud execution. Proposed staged approach:

1. Choose the edition-notes migration as canonical 0015; remove the competing
   Substack revision from Alembic's active graph without losing its reviewed
   SQL or test history. Add an idempotent follow-up that ensures `editions.notes`
   exists for databases where the other 0015 ran. Assess interaction with DK0164
   before touching the edition schema.
2. Add the approved edition-status migration as a separate revision: refuse
   any partial edition rows, never update editions, and narrow the CHECK. Test
   upgrades and downgrades against disposable migration-built PostgreSQL databases.
3. Plan the Substack conversion as a later, separate revision and deployment.
   Do not put an unapproved conversion revision into a head that deploys
   automatically. Preflight identity collisions, affected counts, config
   compatibility and concurrent writes; show refreshed results before approval.
   An automatic downgrade that rewrites all Substack sources is unsafe because
   it cannot distinguish pre-existing sources from converted ones. Define a
   reliable rollback strategy before authoring or applying that revision.
4. Draft ADRs, resolve the shared integration failure, verify on a stable
   revision, and obtain human review. Owner later permitted cloud deployment;
   never apply cloud migrations as part of testing, and run a fresh preflight
   before deployment. Substack conversion still needs separate approval.

## Progress
- Owner approved starting in the current shared worktree before DK0164 merges, without changing composition. Classify retryable failures; investigate edition status before deciding.
- The worker maps all non-page-limit compose exceptions to `compose_failed`, so that code alone does not distinguish transient from permanent failures. Unknown failures remain terminal per owner decision.
- The local PostgreSQL `editions` table has no rows; this does not establish production data safety. The repository writes `ready`; `cut.params["partial"]` concerns individual cuts and does not establish edition-status semantics. Owner approved removing the value with a fail-closed migration, tests, schema documentation, and a draft ADR.
- A live-DB regression test demonstrated that `claim_next` claims a pending job already at `max_attempts`. The current implementation excludes exhausted claims and repairs exhausted pending rows to `dead` in bounded, per-user batches; the worker commits repairs even when no job is claimed.
- A live-DB regression test demonstrated that an old execution could finish a newer attempt with the same worker identity. Claims now carry the incremented attempt; completion checks user, running state, worker, and attempt atomically. The worker reports lost claims rather than reporting success. This fences job-state writes, not side effects already committed before completion.
- Added a declared transition graph with all 25 source/destination pairs tested, plus a PostgreSQL finish/reaper race test. The SQL paths use the declared state values and validate the corresponding edges; the broader original one-helper/SQL-literal acceptance claim is not yet proved.
- A locked stale row blocked the unbounded reaper. It now processes bounded batches with `FOR UPDATE SKIP LOCKED`; a PostgreSQL test locks one stale row and proves another is recovered.
- Generic prepared plans cannot use the pending partial index for a parameterized state predicate. An `EXPLAIN` comparison confirmed this; fixed SQL state predicates remain deliberately duplicated, with behavior covered by queue tests. Do not claim that a literal exists only in the lifecycle declaration.
- A migration-versioned PostgreSQL database check confirms the job-state CHECK matches the lifecycle enum. Earlier extended worker runs twice failed a composition teaser assertion; the test passed alone and the subsequent complete slow suite passed after the owner reported DK0164 stable.
- Isolated PostgreSQL migration tests cover ambiguous-0015 repair, source preservation, status upgrade/downgrade, partial-row refusal and lock timeout. Alembic reports one head, 0017. Schema docs were generated and checked against a disposable migration-built local database.
- `make verify-full` passed after the local test database was upgraded: 1,178 fast tests, 484 slow tests, 1,156 Vitest tests and 466 Playwright tests; six fast tests skipped. Svelte, Ruff, Pyrefly and import boundaries passed. The Makefile says Docker boot runs in CI; this command did not run it locally.
- Owner confirmed no application was running and approved cloud migration. The database backup is `harness-local/backups/cloud-before-dk0167-20261107T205345Z.dump` (0600; archive catalog readable, restore not tested). Fresh preflight found 0015, no partial editions and notes present. The advisory-locked migration runner advanced it to 0017; postflight confirmed the ready-only status CHECK, zero partial editions, notes present and unchanged count of 293 RSS Substack candidates. No source conversion ran.

## Recall
### 2026-11-07T19:18:38+00:00 editions: none
### 2026-11-07T19:18:39+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-07T21:04:03+00:00 ingestion: INBOX, INBOX, INBOX
### 2026-11-07T21:04:03+00:00 sources: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/services/job_lifecycle.py`, `backend/app/services/jobs.py`, `backend/app/worker.py`
- `backend/migrations/versions/20261107_1000_0016_repair_edition_notes.py`, `backend/migrations/versions/20261107_1100_0017_edition_ready_status.py`
- `backend/migrations/deferred/20261030_0900_0015_substack_plugin.py`
- `backend/tests/test_migration_graph.py`, `backend/tests/test_migration_edition_status.py`, `backend/tests/test_job_lifecycle.py`, `backend/tests/test_job_queue.py`, `backend/tests/test_worker_observability.py`
- `docs/adr/0055-reconcile-edition-migration-history.md` (draft), `docs/schema.md`
- Protected local cloud backup: `harness-local/backups/cloud-before-dk0167-20261107T205345Z.dump`.

## Claims
- kind: command_ran
  command: uv run pytest backend/tests/test_job_lifecycle.py backend/tests/test_job_queue.py -q -m 'slow or not slow'
  result: pass; 48 tests, including a forced generic-plan partial-index eligibility check
- kind: command_ran
  command: uv run pytest backend/tests/test_worker_observability.py -q -m 'slow or not slow'
  result: pass; six tests
- kind: command_ran
  command: uv run pytest backend/tests/test_substack_db.py -q -m slow -k source_health_failure_threshold_and_recovery
  result: pass; one PostgreSQL test covers failures 1–4 and recovery after naming the threshold
- kind: command_ran
  command: uv run ruff check backend/tests/test_substack_db.py backend/app/repositories/sources.py
  result: pass
- kind: command_ran
  command: make verify-full
  result: pass; 1178 fast, 484 slow, 1156 Vitest and 466 Playwright tests passed; 6 fast tests skipped; Docker boot not run by this Makefile target
- kind: file_exists
  path: docs/adr/0055-reconcile-edition-migration-history.md
- kind: criterion_met
  criterion: cloud edition status no longer allows partial; immutable editions and source plugins were not rewritten
  evidence: preflight and postflight metadata queries; cloud migration runner reached 000000000017; RSS Substack candidate count unchanged

## Blockers
- Lifecycle work is partial: claim and stale-recovery source literals and transition destinations now come from validated transition objects, preserving generic-plan partial-index eligibility. Dedupe and other consumers still repeat state predicates; the original single-declaration and one-helper criteria remain unmet. Review SQL construction and complete the remaining consumers before declaring the task done.
- Claim fencing protects the final job update, not work already committed by the handler. For example, compose commits the edition before `finish_job`; retries can repeat work. Do not claim exactly-once execution.
- Determine whether to retain the unrelated source-health threshold cleanup in this task. Do not disturb the owner's concurrent source changes.
- Draft ADR-0055 requires human review. An older application deployment expecting migration 0015 will fail readiness against the upgraded cloud database; the owner confirmed no application was running.
- Source conversion is deferred. Owner chose to plan it and requires a fresh preflight and separate approval before cloud execution; the old downgrade is unsafe for pre-existing Substack sources.

## Terminal Status
- **Current state:** IN_PROGRESS — lifecycle implementation and cloud schema migration applied; review and remaining scope decisions outstanding.
- **Next action:** Review the lifecycle transition design and delivery guarantees; resolve source-health scope and obtain ADR review. Plan Substack conversion separately.
- **PR:**
- **Merge commit:**

## Verification

```bash
make verify-full  # passed; see Claims and Progress for counts and limitations
```
