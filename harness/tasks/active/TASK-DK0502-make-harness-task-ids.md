---
id: TASK-DK0502
title: "Make harness task ids unique"
owner: "Dhruv Khatod"
branch: ""
base: "192596f6a36b3416ab5bac3d08bc1038968362bb"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

`harness task new` must never mint an id that exists in this checkout, in any
local worktree (including untracked files), or on any local branch. Done means the
collision fixtures fail before the change and pass after it, and a real `task new`
in this worktree chooses an id above all branch ids.

## Non-goals

No daemon, lock server, remote refs, id-format change, or legacy-id migration.
No changes outside `harness/bin/tasks.py` and `harness/tests/test_task_ids.py`.

## Definition
- **Assumptions and readings:** "Exists anywhere" means local task files in every worktree and trees under `refs/heads/`; `harness.toml` has no doc trigger for `harness/`, so no ADR is needed. Read `harness/bin/tasks.py:179-250` and `harness/tests/test_task_ids.py` first.
- **Questions asked:** none needed — the brief named the invariant and accepted the same-second race.
- **Beyond the ask:** Refuse an explicit `--id` that is already used anywhere, so the override cannot reintroduce a collision.
- **Raw material:** `next_task_id()` at `harness/bin/tasks.py:231`, `git worktree list --porcelain`, `git ls-tree` over `refs/heads`, two failing fixtures, and the real repo with about 50 worktrees.
- **Method and tools:** Red-first pytest fixtures with real git worktrees and branches; one `used_task_ids()` union; ruff, format check, pyrefly on changed files; CLI dog-food.
- **Independent proof:** At base the fixtures minted `TASK-DK0001`; after the change they mint `TASK-DK0006` and `TASK-DK0008`. A real `task new` here minted `TASK-DK0502`, above the `DK0501` branch id.
- **Rewritten ask:** Union all locally visible task ids in one function, use it for derived and explicit ids, and prove cross-worktree and cross-branch collisions are refused with focused tests.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** A contributor running `task new` in any worktree, and later captures and PR titles that name the task.
- **Plausible failure:** A task file untracked in a sibling worktree or committed only on an unchecked-out branch is invisible to a local glob.
- **Falsifier:** Two pytest fixtures with real git worktrees and branches. Valid cases: the existing per-author counter tests stay green.

## Plan
1. Write the two red fixtures and confirm they fail at base.
2. Add `used_task_ids()` and route derived and explicit ids through it.
3. Run focused tests, static checks on changed files, and the real CLI.

## Progress
- 2026-11-30: Red fixtures failed (`TASK-DK0001` twice); union added; 15 focused tests and static checks pass; real CLI minted `TASK-DK0502`.

## Recall
### 2026-11-30T00:41:56+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness/bin/tasks.py`, `harness/tests/test_task_ids.py` (worktree `lane/task-ids-unique`).
- Local design: `harness-local/agent-workflow/evidence/task-ids/DESIGN.md`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Untracked ids in another worktree are skipped | `uv run pytest -q harness/tests/test_task_ids.py -k skips` (base, then fix) | 2 failed at base; `TASK-DK0006-fresh.md` after | Concurrent `task new` calls in two worktrees in one second |
| A branch-only committed id is skipped and an explicit `--id` clash refused | same fixture; `--id TASK-DK0007` | new id `TASK-DK0008-fresh.md`; clash returns nonzero | Remote refs and ids on other machines |
| Existing id behaviour still holds | `uv run pytest -q harness/tests/test_task_ids.py` | 15 passed in 3.68 s | Other harness test modules and the full gate |
| Changed files are clean | `uv run ruff check ...`, `uv run ruff format --check ...`, `uv run pyrefly check ...` | all rc=0 | Whole-repo lint/type state |
| The fixed CLI mints a real unique id here | `uv run harness/bin/harness.py task new --title 'Make harness task ids unique'` | `created harness/tasks/active/TASK-DK0502-make-harness-task-ids.md` (rc=0) | That another checkout cannot mint DK0502 before it merges |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- none

## Terminal Status
- **Current state:** EVIDENCE exit; focused checks pass; not merged.
- **Next action:** Manager reviews the diff and runs the canonical gate on the final revision.
- **PR:**
- **Merge commit:**

## Verification

Focused lane checks (no full gate; `--skip-verify` used for READY_FOR_REVIEW):

``` bash
uv run pytest -q harness/tests/test_task_ids.py            # 15 passed in 3.68 s
uv run ruff check harness/bin/tasks.py harness/tests/test_task_ids.py
uv run ruff format --check harness/bin/tasks.py harness/tests/test_task_ids.py
uv run pyrefly check harness/bin/tasks.py harness/tests/test_task_ids.py
uv run harness/bin/harness.py recall --domain tooling --for TASK-DK0502
uv run harness/bin/harness.py task new --title 'Make harness task ids unique'
```
