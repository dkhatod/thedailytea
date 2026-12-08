---
id: TASK-DK0417
title: "The gate's parallel run is trustworthy: every xdist worker owns its world"
owner: "Dhruv Khatod"
branch: ""
base: "a847280231183e3cb40bb2bee9c903ce8987deb6"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "testing"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-18"
updated: "2026-11-18"
---

## Goal

<One or two sentences. What does "done" mean? Be precise enough that the
final claim can be verified against it.>

## Non-goals

<What this task deliberately does NOT touch.>

## Definition
- **Assumptions and readings:** Routine infrastructure repair, one sentence per field.
  Five backend test files pass 78/78 serially and fail 13+17 under xdist `-n auto` in both
  the r8 tree and its base commit — worker state bleed, not a diff's defect.
- **Questions asked:** None; the owner ruled `-n auto` (never a fixed -n) and the lane
  was delegated (agent f0930dc8).
- **Beyond the ask:** A red under the gate's parallel run always means the diff.
- **Raw material:** backend/tests/conftest.py's own database pattern; the five files;
  the stash proof recorded as capture 8bcd5c89.
- **Method and tools:** Reproduce, name the shared resource, isolate per worker; no
  serial marks, no weakened assertions.
- **Independent proof:** The five files green under -n auto alone and in the full fast
  suite; no new fixed -n anywhere.
- **Rewritten ask:** Make `make verify-fast`'s parallel line trustworthy for any diff.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan
1.
2.
3.

## Progress
- <date>: <what happened, what was decided>

- 2026-11-19 (r9): LANE COMPLETE. The shared resource named with three proofs (a
  cross-worker DELETE FROM users, a whole-table UPDATE profiles deadlock, work_tick's
  SKIP LOCKED claiming another worker's source check). Fix: per-worker disposable
  Postgres in tests/db_server.py (created empty, alembic-migrated, dropped on exit,
  named <base>_<worker>_<pid>); conftest keeps only the hooks; serial untouched. The
  five files 14+17 failed -> 78 passed x3, serial 78; full suites at HEAD: slow 572
  passed, not-slow 2880 passed 0 failed. Wider class found and named: signup/login/
  notebook_prefs/edition_api and friends bled too (spot-checked green serially at
  base). Manager verified the main tree and healed one casualty: the judge lane's
  turn limit left rhythm.py importing a fill.py that never landed; reconstructed
  verbatim from HEAD (cast tests 36 green against it).

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| <one sentence a reader would recognise> | `<exact command>` or `path/to/artifact.json` -> `<field>` | <the number or the pass count> | <what this does not cover> |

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
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
