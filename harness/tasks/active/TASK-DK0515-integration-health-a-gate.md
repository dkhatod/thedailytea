---
id: TASK-DK0515
title: "Integration health: a gate that tells the truth before Edition 1"
owner: "Dhruv Khatod"
branch: ""
base: "51cab56477d1545dddff9ba77b8742862950b0ff"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

Reproduce all nine red items at base 51cab564, state each cause, and fix the
cause. Reach a green `make verify-fast` on this lane's tip and name the cause
of every remaining `make verify-full` failure. Do not delete or skip tests.

## Non-goals

No reader-visible design change. No parallel lanes' product files except where
a reproduced failure forces a fix. No PR, no merge, no shared-checkout edit.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** "Red" means a failing command at 51cab564, not a
  note in a handoff. A stale oracle may change only with a written reason and a
  same-oracle check. Each fix is one small commit. The brief's `harness task
  new --base` is item 9, a defect to fix, not an available flag today.
- **Questions asked:** KICKOFF asks the manager who owns files that parallel
  lanes also edit, and whether slow tests get the repo's existing slow marker
  or a shared composed fixture. No answer yet.
- **Beyond the ask:** Record a reproducible red-before / green-after command
  pair per item, so a future gate can distinguish a real regression from a
  stale oracle without reading this report.
- **Raw material:** The failing commands and their full output at 51cab564;
  pytest and pyrefly output; the pinned test and harness source; the repo's own
  slow-test policy; the corpus files each heavy test reads.
- **Method and tools:** Reproduce before editing. Use memguard and the heavy
  lock for corpus-heavy runs. Use git history to find the first bad commit.
  Write a failing regression test before each fix. Run focused tests only.
- **Independent proof:** Each item's command result at base and tip; a green
  `make verify-fast` on the tip; the harness tests for `--base`; named,
  classified `verify-full` failures.
- **Rewritten ask:** Reproduce the nine named failures at the pinned base with
  exact commands. Find the cause of each. Fix causes with one small commit
  each, or refresh a stale oracle with a written reason. Add a failing test
  first. Leave every test in place. Show base-before and tip-after results and
  run a green fast gate. Report every remaining full-gate failure by cause and
  owner.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The Edition 1 merge gate and the lanes building on
  lane/integration need a gate whose red and green both mean what they say.
- **Plausible failure:** A test is refreshed to match broken output; a fix
  passes its helper but not the consuming path; a slow test is skipped instead
  of sped up; a fix collides with a parallel lane's edit.
- **Falsifier:** Run each item's exact command at base and at tip on the same
  oracle; add a regression test that fails at base; check overlapping paths
  against parallel branches before edit.

## Plan
1. Reproduce the nine items at the pinned base and write one cause per item.
2. Exit KICKOFF for the manager's ruling.
3. After approval: failing regression tests, then one cause-fix commit per item.
4. Run focused checks, `make verify-fast`, and a split `make verify-full`.

`backend/app/curated/dev/desk_provenance.py` is a new module with one job: it
owns source-desk provenance and the real-bundle compose loop. `review.py` grew
past its 700-line budget when the station read desk maps, so the split keeps
`check_sizes` green; the stated-break fixture moved to `curated_editor_fixtures.py`
for the same reason and is now reusable.

## Progress
- 2026-11-30: Worktree and harness task created at 51cab564; all nine items reproduced.
- 2026-11-30: Manager ruled KICKOFF approved; building D1-D5 and item 4/9 fixes.

## Recall
### 2026-11-30T10:11:37+00:00 composition: RULE-006
### 2026-11-30T10:11:37+00:00 layout: none
### 2026-11-30T10:11:40+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005
### 2026-11-30T10:11:40+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008
### 2026-11-30T10:11:40+00:00 ci: RULE-004
### 2026-11-30T10:11:40+00:00 rendering: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Evidence: `harness-local/agent-workflow/evidence/integration-health/`
  (EXIT-KICKOFF.md, RULING-KICKOFF.md, EXIT-EVIDENCE.md, repro/ logs).
- Commits on lane/integration-health: a0777e96, 659c0fdc, 188c4799, 750467ca,
  f550fe61, f0fac727, 2a04fb95, 8bea7ff3, ec6681cb, 90d3c763, 6ee27da9,
  9016758a. No PR.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| All nine items reproduced at base with cause | `harness-local/agent-workflow/evidence/integration-health/EXIT-KICKOFF.md` | 9 rows, commands + rc | no gate run at kickoff |
| Anilist digest follows accepted schema-12 release entry | `uv run pytest -q backend/tests/test_curated_anilist_facts.py` | 12 passed | only the saved watching day |
| Five editor assertions state rules, not removed features | `uv run pytest -q backend/tests/test_curated_editor.py` | 59 passed | other editor suites not run |
| Eight front pins are deterministic under two seeds | `uv run pytest -q backend/tests/test_curated_covers.py -k 'byte_identical or changed_printed_line'` | 2 passed in 158 s | no visual judgement |
| Whole-repo typing is clean | `uv run pyrefly check . --project-excludes 'harness-local/**' --project-excludes 'frontend/scripts/**'` | 0 errors | 387 suppressed |
| Sheet-pad regression fails at base, passes with release-page patch | `uv run pytest -q scripts/edition_reel/tests/test_loop.py -k phone_sheet_at_the_shooter` | rc=1 here, rc=0 on lane/release-page | test red until that lane lands |
| Export writes user-scoped desks; station reads them | `uv run python -m unittest discover -s scripts/tests -p test_nightly_export.py` + `uv run pytest -q backend/tests/test_curated_dev_review.py -k 'stated_day_supplies or unstated_real_day'` | 13 + 2 passed | no live DB export run |
| Fallback routes are explicit refused rows | `uv run pytest -q scripts/edition_reel/tests/test_routes_fired.py` | 5 passed | selection unchanged by ruling |
| Harness task new accepts an explicit base | `uv run pytest -q harness/tests/test_gate.py -k task_new` | 3 passed | no other harness commands touched |
| verify-fast static stages pass | `make verify-fast` log | ruff/pyrefly/import-linter/check_sizes/svelte-check pass | pytest has 3 pre-existing failures |
| verify-fast cannot be green on this tip | `repro/verify-fast.log` | rc=2; failed=3, passed=1517 | cause and base proof in EVIDENCE |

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
- D2 test stays red until lane/release-page lands.
- Three verify-fast failures and one Vitest failure are pre-existing at base;
  D4 forbids the route-selection change that would fix the route fallback.

## Terminal Status
- **Current state:** EVIDENCE exit; branch built and committed, gates reported.
- **Next action:** manager reviews EVIDENCE; merge release-page before demanding a green fast gate.
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```
