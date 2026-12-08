---
id: TASK-DK0508
title: "Merge batch two and gate once"
owner: "Dhruv Khatod"
branch: "lane/merge-batch-2"
base: "9d8a483d548c977036b682e14c70874e4f60fd44"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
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
- 2026-11-30: PERF merged `63df39f2`, SCORE merged `409e30d7` (seven schema conflicts, all taken as 11); guard, turn rows, focused consumers, two-seed guard, one timing, J5 reconciliation and reel completed; product tip `3b02f7c6`.

## Recall
### 2026-11-30T02:55:38+00:00 composition: RULE-006
### 2026-11-30T02:55:38+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Worktree `/Users/dkat/Documents/cs/thedailytea-wt/merge-batch-2`, branch `lane/merge-batch-2`, runtime tip `3b02f7c6`; final tip is the following task-record commit.
- `harness-local/agent-workflow/evidence/merge-batch-2/{DESIGN.md,SELF-REVIEW.md,SMART-CHECK.md,FOCUSED-TESTS.md,TURN-BYTE.md,TIMINGS.md,J5-REEL-RECONCILIATION.md,REEL-DIFF.md,probe_*.py,select_focused.sh,turn-rows.json,two-seed-*.json,j5-reconciliation.json,hard-day-timing.json,focused-tests.log,reel-run.log}`.
- Copied baseline `reel-baseline-6306a371/` (directory digest `88701e819…`); new reel `reel-final/`.
- No PR, no push, no change to `lane/integration`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Both accepted lanes land on one tip | `git log --oneline 9d8a483d..HEAD`, `git diff --check`; product tip `f42c0ae1`, runtime tip `3b02f7c6`; final tip is the following task-record commit | Three merge/fix commits; schema 11 resolved in seven files; no conflict markers | BL-1 and real-days are later batches by ruling |
| Every consumer of a changed module was tested | `select_focused.sh` grep: 18 modules, 88 direct-import files + four lane tests; `focused-tests.log` | 1249 passed; 4 red classified (3 merge-introduced fixed, 1 pre-existing base red) | No whole fast/full gate by owner steer |
| The paper is deterministic and frozen days keep their bytes | `two-seed-diff.json` and `turn-rows.json` | 24/24 frame digests equal across seeds; 12/12 days printed-equal with and without two-desk rows | Two seeds; no real-day turn win; nightly day-29 pictures incomplete |
| The reel diff is fully explained | `REEL-DIFF.md`, `reel-run.log`, copied baseline sha `88701e81…` | 24 rows (20 candidate-budget, 4 new-nightly), 0 pixel/route rows, rc 0 | Nightly day-29 had 5 uncached image hashes; no visual verdict |
| The hard-day compose time stays inside the perf target | `hard-day-timing.json`, heavy lock, one run | compose A4+phone 8.748 s, total 10.931 s | One run; no five-run median or +10 % gate claim |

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
- None for this batch. Pre-existing out-of-scope red: `test_curated_spine_rules.py::test_no_row_stands_flush_on_the_rule_above_it` (8 identical rows at exact base `9d8a483d`). No real-day two-desk win or contour improvement was found; named in `TURN-BYTE.md`.

## Terminal Status
- **Current state:** smart check complete; gated READY_FOR_REVIEW with `--skip-verify`.
- **Next action:** manager reviews evidence and decides promotion; do not merge into `lane/integration` from this lane.
- **PR:** none
- **Merge commit:** `63df39f2` + `409e30d7` + `f42c0ae1` + `3b02f7c6` (final tip)

## Verification

No `make verify-fast`/`verify-full`: `STEER-NO-GATE.md` governs. Gate invoked with `--skip-verify`, citing `SMART-CHECK.md`, `FOCUSED-TESTS.md`, `TURN-BYTE.md`, `REEL-DIFF.md` and `TIMINGS.md`.
