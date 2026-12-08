---
id: TASK-DK0501
title: "Merge batch 1 foundations into lane/integration"
owner: "Dhruv Khatod"
branch: "lane/integration"
base: "192596f6a36b3416ab5bac3d08bc1038968362bb"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

Land the five accepted batch-1 lanes on `lane/integration` in the brief's order, then `lane/perf` when accepted. Prove each conflict at the seam with a focused test. Run one full gate on the final revision and re-run the edition reel there.

## Non-goals

This task does not change product behaviour, open a PR, push, or start the frontend-type and perf code lanes. It does not merge later batches or fix defects found in another lane.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The brief's merge order is binding. Each EVIDENCE and RULING file is the acceptance record for its lane. Focused tests run after each merge. The full gate runs once at the end, after perf, under the heavy lock. This merge is routine integration: accepted commits move, conflicts resolve at named seams.
- **Questions asked:** None needed — the brief names the order, the seams, the schema number and the gate. A product question exits before a conflict is guessed. Manager correction 2026-11-30: `npm run check` (sync + svelte-check) is green at base and HEAD; the 230-error claim came from raw svelte-check without sync. The gate must be green.
- **Beyond the ask:** Name each conflict with its reason and the ruling that decides it. Capture the exact svelte-check set diff against base instead of a green/red word.
- **Raw material:** The branch tips and their diffs, the EVIDENCE and RULING files in `harness-local/agent-workflow/evidence/`, the probe and rig3 r7 rows, the real schema fragments, and the reel's `diff.jsonl`.
- **Method and tools:** `git merge --no-ff` per branch in the integration worktree with an explicit per-merge message; `git grep` for the seam contracts; scoped pytest and static checks per merge; the heavy lock plus one full gate at the end.
- **Independent proof:** Focused tests of the touched modules, the probe and rig3 r7 rows, `make verify-fast` and `make verify-full` on the final revision (including a green `npm run check` with `svelte-kit sync`), and a reel run with every `diff.jsonl` row explained.
- **Rewritten ask:** Merge the four accepted branches in the stated order into `lane/integration`; resolve each seam conflict with its ruling and a reason; run focused tests after each merge; run one full gate and one reel on the final tip; report exact results.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** Downstream composition lanes and the owner use one integration branch with all foundations merged.
- **Plausible failure:** A resolution keeps one lane's field name or schema number and silently drops the other's contract; tests pass on an unmerged tip; a frontend error is excused as baseline when `npm run check` was never run.
- **Falsifier:** Scoped tests of `contracts/page_plan.py`, `contracts/facts.py`, `words.json` and the schema fragments after each merge; the probe and rig3 r7 rows; the final reel on the merged tip.

## Plan
1. Create and frame this task; run recall for the touched domains.
2. Merge `lane/j5-build`, `lane/formroute-seam-build`, `lane/picture-facts-build`, `lane/edition-reel`, `lane/task-ids-unique` (manager addition), then `lane/perf` when accepted.
3. Resolve each conflict at the named seams with an explicit reason; run focused tests after each merge.
4. Run the one full gate under the heavy lock on the final tip; re-run the edition reel and explain each `diff.jsonl` row.
5. Update each lane task to READY_FOR_REVIEW with `--skip-verify` citing the batch gate.

## Progress
- 2026-11-30: Task framed; merge order and evidence records read.
- 2026-11-30: Manager correction: the frontend gate is green at base with `npm run check`; a red result on the merged tip is a regression, not a baseline.
- 2026-11-30: Merged j5 (`34569aa8`), formroute (`3aab6dc9`), picture facts (`533f53b0`, five conflicts resolved), edition reel (`abaf1835`) and task-ids-unique (`6306a371`). Reasons and commands: `harness-local/agent-workflow/evidence/merge-batch-1/MERGE-LOG.md`.
- 2026-11-30: Focused probes green on the merged tip. Frontend check green after `npm ci` in the worktree; a symlinked `node_modules` falsely reported 230 errors.
- 2026-11-30: Manager ruling: gate batch 1 without `lane/perf`; perf lands in batch 2. `make verify-fast` under the heavy lock: ruff/pyrefly/import-linter/sizes green; pytest 3764 passed, 5 failed (all 300 s per-test timeouts), 59 not run after `-x`, rc 2 in 667 s. `make verify-full` was not started (manager steer).
- 2026-11-30: All five timeout IDs fail identically at base `192596f6` and at tip `6306a371` under the same 45 s guard (`evidence/merge-batch-1/classification.log`): pre-existing perf defects, not merge-caused. No fix applied in this lane.
- 2026-11-30: Reel re-run on `6306a371` with the base reel as `--previous` and the warmed picture cache: rc 0, 10 days, 20 sheets, compose 62.3 s, shoot 14.1 s, 0 uncached requests; 4 `diff.jsonl` rows, all `reason_changed` (`layout.candidate_budget` added), no route or pixel changes. Routes and reason codes per day: `evidence/merge-batch-1/HANDOFF.md`.
- 2026-11-30: Manager closed J5 PROOF; merged its task-record-only tip `8f69c347` as `54168e34` and re-promoted `TASK-DK0486` with `--skip-verify` and the batch commands. Product code is unchanged from `6306a371`, so gate and reel evidence stand. Removed the clean `j5-build` worktree per the PROOF ruling; killed the reel's orphan vite listener on port 4193.

## Recall
### 2026-11-30T00:39:06+00:00 composition: RULE-006
### 2026-11-30T00:39:06+00:00 schema: none
### 2026-11-30T00:39:06+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005
### 2026-11-30T00:39:06+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Merge commits on `lane/integration`; batch gate logs under `harness-local/agent-workflow/evidence/merge-batch-1/`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The five accepted branches are merged on `lane/integration` in order | `git log --oneline --first-parent 192596f6..HEAD` -> merge commits `34569aa8`, `3aab6dc9`, `533f53b0`, `abaf1835`, `6306a371` | 5 merge commits, no unmerged paths | `lane/perf` is not merged; the fast gate is red on pre-existing timeouts, so no full gate was run |
| The picture-facts conflicts keep both lanes' contracts | `uv run pytest -q -p no:randomly backend/tests/test_picture_facts_family.py ... backend/tests/test_curated_anime_look.py` | 86 passed in 2.86 s, memguard 3500/300 rc 0 | does not cover the full suite or rendered pages |
| The extension-arrival probe still passes after both seam merges | `uv run --offline pytest -q backend/tests/test_extension_arrival_probe.py` in a detached worktree at `6306a371` with `probe/arrival/` | 5 passed in 0.63 s, peak 209 MB | the arrival is reconstructed data, not a plugin fetch |
| The generated PageRole contract agrees across Python and TS | `uv run python scripts/gen_page_roles.py --check` | `page roles in sync` | no browser check of rendered role use |
| The reel's falsifiers pass with real data | `uv run pytest -q scripts/edition_reel/tests` | 8 passed in 0.41 s, peak 70 MB | the falsifiers do not judge the pictures; the separate reel run does |
| The one fast batch gate ran on the final tip | `make verify-fast` under the heavy lock -> `evidence/merge-batch-1/verify-fast.log` | ruff, pyrefly (0 errors, 292 suppressed), import-linter (13 kept), sizes (0 problems) passed; pytest 3764 passed / 5 failed / 48 skipped / 3 xfail, rc 2, 667 s | red, not a pass; `make verify-full` was not started |
| All five fast-gate failures predate the merges | same five IDs at `192596f6` and `6306a371`, 45 s per-test guard -> `evidence/merge-batch-1/classification.log` | 5/5 fail at base and 5/5 fail at tip, same reason class (compose/layout/deepcopy timeouts) | a 45 s guard is stricter than the gate's 300 s; the 300 s base run was not repeated |
| The observer message is misleading, not a second failure | `harness/bin/tdt_test_visibility/run_core.py:521-533` plus `events.jsonl` `stage.end` `exit=2` | the phrase is printed for every `observer_code == 2`, including a real child exit 2; `summary.json` counts 5 failed | does not change the gate result; it only explains the wording |
| The reel shows no product change from the merges | `make reel` with base reel as `--previous`, `evidence/merge-batch-1/reel.log` and `diff.jsonl` | 4 rows, all `reason_changed`; each adds `plan:layout.candidate_budget` from J5's bounded search; no pixel, rid, picture or route changes; `shoot-failures.json` `[]` | reused base sheets would prove input keys only; all 10 days were recomposed here |
| The unique-task-id tests pass on the merged tree | `uv run pytest -q harness/tests/test_task_ids.py` | 16 passed in 4.13 s | no other harness tests were run |
| The frontend check is green on the merged tip | `cd frontend && npm run check` after `npm ci` in the worktree -> `check-own-node-modules.log` | 0 errors, 0 warnings, rc 0 | not run on the final tip after perf |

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
- `make verify-fast` is red on five pre-existing per-test timeouts; manager steer forbids `make verify-full` while fast is red. The full gate remains unproved.
- `lane/perf` lands in batch 2; its fix may remove the pre-existing timeouts, but it is not merged here.

## Terminal Status
- **Current state:** five batch merges at `6306a371`; one fast gate run (red on pre-existing timeouts); reel re-run and explained; no merge-caused failure found.
- **Promotions:** `TASK-DK0491`, `TASK-DK0500` and this task promoted to READY_FOR_REVIEW with `--skip-verify`, citing the fast gate, the classification and the reel evidence; `TASK-DK0502` was already READY_FOR_REVIEW.
- **Next action:** manager decides whether the red fast gate blocks batch-1 merge approval, or waits for the batch-2 perf fix and re-gates.
- **PR:** none — manager decides.
- **Merge commit:** `54168e34` (latest; J5 PROOF task record). Gate and reel evidence are for the product-code tip `6306a37138337cbb188ad1b9957dcc7e6331ecb3`; earlier merges are listed in Progress.

## Verification

``` bash
make verify-fast
```
