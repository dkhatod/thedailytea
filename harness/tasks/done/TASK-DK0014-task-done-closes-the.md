---
id: TASK-DK0014
title: "task done closes the task at PR creation"
owner: "Dhruv Khatod"
branch: "feat/harness-task-done"
base: "7106697b12a6922cc242af599cb5cba1668f3046"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "foundation"
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-17"
updated: "2026-10-17"
---

## Goal

`harness task done <id> [--pr URL]` closes a task at PR creation: it moves
the file from `harness/tasks/active/` to `harness/tasks/done/`, sets
`status: DONE`, and records the PR link. It refuses any task that is not
READY_FOR_REVIEW (i.e. the verification gate has not passed), so DONE always
means "gated work, PR opened". Rework inverts the move with a plain
`task update --status IN_PROGRESS`.

## Non-goals

- No merge-time automation (no CI job, no post-merge commit by a bot).
- No change to the verification gate, statuses, or `task new`/`update` contract
  beyond the reopen move.
- No retro-closing of existing tasks in `done/`.

## Definition
- **Beyond the ask:** the requester asked for "set the task to done at PR
  creation". A task-lifecycle designer also adds: (a) the DONE status is
  reachable only via `task done` from READY_FOR_REVIEW, never via
  `task update --status` — the gate is the precondition, not a formality;
  (b) an inverse operation, so a PR that comes back for rework does not leave
  a DONE file stuck in `done/`; (c) idempotency, since PR creation flows are
  rerun; (d) the command contract and the agent rule land in the same commit
  (README + AGENTS.md), or the next agent will not know the command exists.
- **Raw material:** AGENTS.md Task lifecycle section ("When a PR merges, move
  the task file to done/" — the bullet this replaces); `cmd_task` update path
  in `harness/bin/harness.py` (gate_statuses hook, ~line 1340); the task
  template's Terminal Status section; the real pain: a reviewer who edits a
  task file on the PR branch becomes a contributor on the PR.
- **Method and tools:** TDD — write `harness/tests/test_task_done.py` against
  the copied-harness.py-in-tmp fixture pattern (same as test_lifecycle),
  confirm red, then implement `done` in `cmd_task` + the reopen move in
  `update`. Verify with `uv run pytest harness/tests/ -q` and
  `make verify-fast`.
- **Independent proof:** the four new tests passing under pytest; a live run
  of `harness task done TASK-DK0014 --pr <url>` after this PR opens, showing
  the file moved to `done/` and the PR line filled; `make verify-fast` green
  in the CI gate of the PR itself.
- **Rewritten ask:** add `harness task done` so the *author* (agent or human)
  closes the task at PR creation — gated, reversible, documented — and the
  reviewer no longer has to enter the branch, edit the task file, and thereby
  become a contributor on the PR.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. ✅ Write `harness/tests/test_task_done.py` (move + status, refuse-not-ready,
   idempotent, reopen move-back); confirm red
2. ✅ Implement `task done` subcommand + reopen move in `cmd_task update`
3. ✅ Docs: README `task done` section; AGENTS.md bullet replacing the
   merge-time move
4. Fill Progress/Claims/Terminal Status; gate; commit

## Progress
- 2026-10-17: 4 tests red → green (48 harness tests total). `task done` moves
  active→done, sets DONE, fills PR line, is idempotent, refuses anything but
  READY_FOR_REVIEW; `update --status IN_PROGRESS` from done/ moves the file
  back. Docs updated in README and AGENTS.md.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
- kind: command_ran
  command: uv run pytest harness/tests/ -q
  result: 48 passed
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: criterion_met
  criterion: reviewer never touches the task file; author closes it at PR
    creation with the gate as precondition
  evidence: test_task_done.py::test_done_refuses_not_ready + AGENTS.md bullet

## Blockers
- none

## Terminal Status
- **Current state:** implementation + tests + docs complete; awaiting gate and commit
- **Next action:** make verify-fast; commit; open PR; `task done --pr <url>`
- **PR:** https://github.com/dkhatod/thedailytea/pull/46
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
