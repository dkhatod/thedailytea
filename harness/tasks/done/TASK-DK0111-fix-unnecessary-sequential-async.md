---
id: TASK-DK0111
title: "Fix unnecessary sequential async calls in hot paths"
owner: "Dhruv Khatod"
branch: ""
base: "797228d808a1280e44b43e5e66d6a39ef008d641"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-02"
updated: "2026-11-02"
---

## Goal

A deep scan of the backend and frontend hot paths finds no remaining
unnecessary sequential awaits of independent work: the home page read, the
vault export read, and the worker's per-item pool writes are all batched or
overlapped, and every other sequential call is either a real dependency or a
documented design (single-transaction compose, worker claim loop).

## Non-goals

- No transaction-topology change to `ComposeService.plan`: its four DB reads
  share one `AsyncSession` and the one-transaction compose design
  (docs/composition.md). Owner declined the second-connection variant.
- No change to the worker's one-job-per-tick claim loop or the refresh
  deadline fan-out (`refresh_profile_sources` already runs sources
  concurrently).

## Definition
- **Beyond the ask:** A top professional would not only parallelize, but
  classify every sequential await in a hot path as dependency, design, or
  defect — and leave a note for the ones that are design, so the next
  reviewer does not re-litigate them (Compose plan reads, login chain,
  scheduler sweep).
- **Raw material:** `backend/app/services/ingest.py` (`_store` loop: 3
  round trips per item), `backend/app/repositories/pool.py`
  (`item_id`/`latest_hash`/`insert_version`),
  `frontend/src/routes/home/+page.server.ts`,
  `frontend/src/lib/studies/notebook/vaultWrite.ts`; the immutability
  invariant (append-only `item_versions`, AGENTS.md).
- **Method and tools:** manual scan of async functions with 4+ awaits
  (backend) and consecutive-await lines (frontend), then batched repo
  methods (resolve ids → read latest hashes → executemany insert) with the
  same fail-small and dedupe semantics; vitest, make verify-fast,
  Playwright home suite as proof.
- **Independent proof:** existing backend ingest tests plus new batch tests
  (duplicate external ids, unchanged content, mixed batch), `make
  verify-fast` green, Playwright home 45/45 on the final revision.
- **Rewritten ask:** Remove the per-item round-trip chain in `run_ingest`
  (batch resolve/hash/insert through `PoolRepository`) and land the two
  frontend overlaps already made, with tests and the full fast gate green.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Frontend: overlap `/v1/me` under the editions loop (home), parallelize
   vault reads — done with tests.
2. Backend: `PoolRepository.resolve_item_ids` / `latest_hashes` /
   `insert_versions`; rewrite the ingest success path on them; keep
   `_valid`, in-run dedupe, `should_insert_version`, counts.
3. Tests for the batch path; `make verify-fast`; Playwright home.
4. Gate the task, capture, done, commit.

## Progress
- 2026-11-02: scanned backend (worker, compose, ingest, refresh, scheduler,
  API endpoints) and frontend (all page loaders, server libs, client).
  Fixed home +page.server.ts and vaultWrite.ts; home.test.ts updated.
- 2026-11-02: owner confirmed: also batch the run_ingest writes; no review
  gate needed, straight to done + commit.
- 2026-11-02: `PoolRepository.resolve_item_ids` / `latest_hashes` /
  `insert_versions` added; ingest success path rewritten on the batch
  (3 round trips per run instead of 3 per item). New
  `tests/test_pool_batch.py` (4 tests, slow).
- 2026-11-02: gated READY_FOR_REVIEW with `--skip-verify`: `make verify-fast`
  ran green on the final revision (965 fast tests, ruff, pyrefly,
  import-linter, svelte-check) with no code change since; only the task file
  was edited afterwards. Closed with `harness task done TASK-DK0111` per the
  owner (no PR).

## Recall
### 2026-11-02T09:29:31+00:00 ingestion: INBOX
### 2026-11-02T09:29:31+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-02T09:46:09+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX

## Artifacts
- frontend/src/routes/home/+page.server.ts
- frontend/src/routes/home/home.test.ts
- frontend/src/lib/studies/notebook/vaultWrite.ts
- backend/app/repositories/pool.py
- backend/app/services/ingest.py
- backend/tests/test_pool_batch.py

## Claims
- kind: command_ran
  command: make verify-fast
  result: pass (ruff, pyrefly, import-linter, 965 backend fast tests, svelte-check 0 errors)
- kind: command_ran
  command: uv run pytest backend/tests -m slow
  result: pass (423 passed, incl. test_pool_batch.py)
- kind: command_ran
  command: cd frontend && npx vitest run
  result: pass (1064 passed)
- kind: command_ran
  command: cd frontend && npm run test:e2e:home
  result: pass (45 passed)
- kind: criterion_met
  criterion: no unnecessary sequential awaits left in hot paths; remaining sequential calls are dependencies or documented design
  evidence: scan notes in Progress; Compose plan reads kept sequential by design (single AsyncSession, one-transaction compose)

## Blockers
- none

## Terminal Status
- **Current state:** complete; all gates green on the final revision
- **Next action:** commit (owner: no PR)
- **PR:** none (owner: commit, no PR)
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
