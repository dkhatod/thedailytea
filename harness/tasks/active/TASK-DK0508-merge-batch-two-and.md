---
id: TASK-DK0508
title: "Merge batch two and gate once"
owner: "Dhruv Khatod"
branch: "lane/merge-batch-2"
base: "9d8a483d548c977036b682e14c70874e4f60fd44"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

Land PERF and SCORE on `lane/integration@9d8a483d` in one merge tip with one honest smart check. Done means: every merged diff read, the guard and turn-row byte condition proved, focused tests of every consumer run, two-seed determinism and one hard-day timing recorded, the reel diff explained, and each task gated with that evidence.

## Non-goals

No merge of BL-1 or real-days, no push, no PR, no change to `lane/integration`, no weakening of a test, no slow markers, no slow-ID timing, no corpus test alone, no `make verify-fast` or `verify-full` (owner steer `STEER-NO-GATE.md`), no sort of colophon reasons (superseded by PERF's printed-order fix), no corpus write.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The binding KICKOFF ruling limits this batch to PERF and SCORE; BL-1 and real-days are later. Two-desk turns are style rows keyed to the destination desk on the unchanged `TurnSpec`. A guard timeout proves slowness, not failure; only an alone runtime above 60 s earns `slow`.
- **Questions asked:** KICKOFF asked five questions; `RULING-KICKOFF.md` accepted all recommendations. DESIGN asked none; `RULING-DESIGN.md` added the byte-equality condition, the supersession of the colophon sort, and a stable baseline copy. Owner then ruled `STEER-NO-GATE.md`: no gates, no slow-ID probes, no slow markers.
- **Beyond the ask:** Prove that dormant two-desk rows do not change frozen bytes, so the gate reports an honest absence of a real-day win instead of an unexplained diff.
- **Raw material:** The two lane worktrees and their uncommitted files, the five classification logs in `evidence/merge-batch-1/`, the pinned corpus (10 real days + 2 nightly days), the batch-1 reel bundle, and the J5 proof fixture JSON and ink check.
- **Method and tools:** Read both lane diffs; commit on their branches with explicit pathspecs; merge; falsifiers first; heavy lock for all timings, corpus and gates; one fast and one full gate on the final tip; reel diff row by row.
- **Independent proof:** Two fresh-process hash seeds, the alone timings, focused pytest and static checks, the reel pixel/reason diff against the copied batch-1 baseline, and the observer records for the two gates.
- **Rewritten ask:** Merge PERF then SCORE, add data-only two-desk turns with a byte-equality guard, run the focused consumer tests, prove determinism and one hard-day timing, reconcile J5 against the reel, and gate each task with that evidence.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The next engine lane and the owner need one honest smart check on a deterministic paper; the merged tasks need Claims backed by it.
- **Plausible failure:** A new turn row could silently change bytes on days where it does not win; a changed module could lose an untested consumer; a guard timeout could be read as a red test.
- **Falsifier:** Compare every reel day with and without the rows; run every test file that imports a changed module; reproduce a `_form_key` mutation red; run the two-seed byte guard.

## Plan
1. Create this worktree and task, commit PERF and SCORE files on their branches, merge in order.
2. Add the `_form_key` guard and the two-desk style rows; prove byte equality on every reel day where no turn wins.
3. Run focused consumer tests (grep census), the two-seed byte guard and one hard-day timing.
4. Reconcile J5, run the reel with the pinned nightly days, explain every diff row.
5. Fill Claims and gate each task with `--skip-verify`, citing the smart checks.

## Progress
- 2026-11-30: KICKOFF and DESIGN ruled. Both lane branches committed; owner steer `STEER-NO-GATE.md` dropped the gates and slow probes.

## Recall
### 2026-11-30T02:55:38+00:00 composition: RULE-006
### 2026-11-30T02:55:38+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005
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
