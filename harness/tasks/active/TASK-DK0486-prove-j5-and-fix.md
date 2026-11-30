---
id: TASK-DK0486
title: "Prove J5 and fix corpus test hangs"
owner: "Dhruv Khatod"
branch: "lane/j5-build"
base: "eeafff28e2809e12c314311831cd6c8d40127ff5"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []
created: "2026-11-29"
updated: "2026-11-30"
---

## Goal

Remove the two corpus-test hangs at their root, add a per-test timeout guard, then prove J5 with a
focused test run, a measured base-vs-branch wall-time table and side-by-side A4 render evidence.
Done means the manager can judge the renders and the +10 % gate from evidence on one machine.

## Non-goals

No merge into `lane/integration`, no route-arbitration change, no visual verdict by this lane,
no whole `make verify-fast` after the owner's smart-testing ruling, and no edits to another
lane's worktree or files. This lane does not open a PR.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** "Own commit" is one pathspec commit on `lane/j5-build`, separate from J5's existing commit; the manager owns integration. "Wall-time gate" is the J4/DESIGN F5 `compose_plans()` pages-phase proxy with five runs per day at base `192596f6` and branch `a7eabdbc`. Renders are evidence for the manager, not a visual verdict from this lane.
- **Questions asked:** KICKOFF Q1–Q3 were answered by `RULING-PROOF-KICKOFF.md`: Q1(a) faulthandler first, then a small root conftest hook; Q2(a) reuse `frontend/scripts/curated-contact-sheet.mjs`; Q3(b) stop at QUESTION before a frozen interface. TASK-DK0485 belonged to the bodycut lane; this task is DK0486 after checking all refs.
- **Beyond the ask:** Fix the shared cause for every lane — one corpus read per process, not a guard in each caller — and make the guard name the stuck test with a faulthandler stack.
- **Raw material:** The two hanging test modules, the faulthandler stacks in `proof-logs/`, `real_day_plans()` and `build_facts` on 30 real days, `timing_j4.py`, the pinned captures `live-2026-11-28-repaired` and `watching-2026-11-15`, `RULING-BUILD.md`, `RULING-PROOF-KICKOFF.md` and DESIGN F5/F6.
- **Method and tools:** systematic debugging (stack first), TDD red-green, built-in `faulthandler_timeout`, a stdlib `setitimer` pytest hook, `functools.cache`, `memguard.sh`, `/tmp/tdt-heavy.lock`, `uv run --with pillow`, slot-1 port 4183.
- **Independent proof:** The exact two modules and 15 J5/consumer modules pass; the guard fails a sleeping test by node id; five locked medians per day in `J5-RAW.json`; contact sheets and per-page judge reasons for the manager to inspect.
- **Rewritten ask:** Diagnose the corpus-test stall at its source, add a per-test guard with a slow allowance, prove J5 on `lane/j5-build` with focused tests, locked base/branch medians and named rendered page diffs without judging the look.

## Budget

The manager sets a proportionate budget and reviews scope, time and cost as work proceeds.

## Exception policy

- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** Every lane's fast gate and the manager judging J5's render diff from real page plans.
- **Plausible failure:** A guard masks a hang or fails a legitimate test; a count proxy is reported as wall time; renders show the wrong revision or omit the target text.
- **Falsifier:** The guard's own sleeping test fails by node id while a `slow`-marked test passes; the two hangs pass after the fix; timed medians include raw samples, SHAs and variants on both sides; contact sheets carry real `layout.judge_comparison` reasons and a positive-control title.

## Plan

1. Set `faulthandler_timeout`, read the stacks, write red tests, fix the shared corpus loader, commit once on `lane/j5-build`.
2. Run focused tests and static checks on the changed files and the J5-touched modules; record wall time and guard defaults.
3. Time base and branch under the heavy lock with five runs per day; compose and render both named days; assemble side-by-side sheets and `J5-RAW.json`.

## Progress

- 2026-11-29: KICKOFF exit; TASK-DK0485 collided with the bodycut lane, so it was deleted and DK0486 created after a repo-wide id check; failure captured.
- 2026-11-29: Rulings answered Q1–Q3; DESIGN-PROOF.md recorded the file-by-file mechanism; faulthandler showed repeated 30-day corpus builds, not an infinite loop.
- 2026-11-29: Red tests written; corpus read cached once per process; root conftest guard added; own commit `a7eabdbc`.
- 2026-11-30: Focused 288-test run passed. Two whole-gate attempts were not passes: 120 s guard failed 8 legitimate xdist tests; the 300 s run was killed by memguard at 1800 s. The owner then ruled that this lane runs no whole gate; the manager owns it in the integration batch.
- 2026-11-30: Locked F5 medians pass on all three days; two-day compose and side-by-side sheets produced; lesson and success captured.

## Recall

### 2026-11-29T22:58:27+00:00 composition: RULE-006
### 2026-11-29T22:58:27+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005
### 2026-11-29T22:58:27+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008, INBOX

## Artifacts

- Own commit: `a7eabdbc32f7304c4cca5cc916a5c64ba15ed5d5` (`tests: load the corpus once and guard stuck tests`).
- Timings and render evidence: `harness-local/agent-workflow/evidence/judge-j5/J5-RAW.json` and `.../render/` (four page-plan fixtures, four contact sheets, two side-by-side sheets, per-revision reasons).
- Logs and probes: `harness-local/agent-workflow/evidence/judge-j5/proof-logs/` and `.../render/`.
- Design: `harness-local/agent-workflow/evidence/judge-j5/DESIGN-PROOF.md`; full narrative: `.../EVIDENCE-PROOF.md`.
- No PR, no merge.

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| The two corpus-test stalls are fixed at the shared loader. | `memguard.sh 3000 900 uv run pytest -q -p no:randomly` over `test_curated_reading_front.py`, `test_curated_covers.py` and 15 J5/consumer modules -> `proof-logs/focused-final.log` | 288 passed, rc 0, 615.91 s test time, 620 s wall | The whole fast gate did not complete in this lane; the manager runs it in the integration batch. |
| The per-test guard fails a stuck test by node id and allows `slow`. | `uv run pytest -q backend/tests/test_per_test_timeout.py` -> `proof-logs/guard-after-timeout-change-final.log` | 3 passed, rc 0, 2.88 s | No evidence for Windows or threaded runners; `setitimer` is Unix-only. |
| J5 meets the F5 +10 % wall-time gate on all three days. | `J5-RAW.json -> gate.days[*].delta_pct`, locked `/tmp/tdt-heavy.lock`, five runs per day, variants on both sides | −39.66 %, −47.17 %, −18.23 %; all `within_plus_10_pct` | Contended runs are labelled and excluded; no statistical test beyond medians. |
| The changed pages are named with their judge reasons. | `J5-RAW.json -> renders`, `render/side-by-side-*.png` | live page 11; watching pages 1 and 6; reasons and positive-control text recorded | No visual verdict; the manager judges the sheets. |

## Blockers

- None. The 1800 s memguard kill is a finding, not a blocker: the owner ruled that the whole gate belongs to the integration batch.

## Terminal Status

- **Current state:** READY_FOR_REVIEW, gated with `--skip-verify` on the owner's smart-testing ruling; proof head `a7eabdbc`, task-record head `8f69c347`, merged into `lane/integration` at `54168e34`.
- **Next action:** Manager decides whether the red batch fast gate on five pre-existing timeouts blocks merge approval; no full gate was run while fast was red.
- **PR:** none; the manager opens it.
- **Merge commit:** `54168e34` in `lane/integration` (J5 PROOF task record; product code `a7eabdbc` was merged at `34569aa8`).

## Verification

``` bash
# Focused proof run (owner ruling, 2026-11-30)
cd /Users/dkat/Documents/cs/thedailytea-wt/j5-build
memguard.sh 3000 900 uv run pytest -q -p no:randomly <two hangs + 15 J5/consumer modules>
uv run ruff check --output-format concise <changed files>
uv run pyrefly check <changed files> --project-excludes 'harness-local/**' --project-excludes 'frontend/scripts/**'
uv run lint-imports
# Whole make verify-fast is owned by the manager's integration batch.
```

Batch evidence (TASK-DK0501, 2026-11-30): `make verify-fast` under the heavy lock on
`6306a371` -> rc 2, 667 s; static checks green, 3764 passed / 5 failed, all five failures
pre-existing per-test timeouts (classified at base and tip with a 45 s guard in
`evidence/merge-batch-1/classification.log`). The reel on that tip added only
`plan:layout.candidate_budget` reasons on two days; the manager's ruling names the budget
note on watching-15 as the open visual check. `make verify-full` was not run; manager steer
forbids it while fast is red. Promotion uses `--skip-verify` and cites that batch evidence.
