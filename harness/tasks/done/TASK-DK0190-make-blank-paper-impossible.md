---
id: TASK-DK0190
title: "Make blank paper impossible to miss"
owner: "Dhruv Khatod"
branch: ""
base: "4fb9574ab96bc8c303e7dce02e12aa938272e0c9"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-08"
updated: "2026-11-11"
---

## Goal

Every experiment reports how much of each page it used, so a sheet of air is a
number in the run output and the dashboard, not something the owner has to spot
by eye. Done means: `make workbench` prints fill per experiment, the dashboard
lists the short pages, and a page within the contract's soft bottom is the only
one that reads as full.


## Non-goals

No change to `backend/app/composition`, no change to the page contract, no new
composer version, no attempt to make any experiment fill a page (that is
TASK-DK0191). This task only measures and reports.


## Definition
- **Assumptions and readings:** the owner asked why pages A7-A15 of the `shapes`
  experiment are mostly blank. Two readings: (a) the experiment is crude, (b)
  the paper's rule for a full page is not enforced. Both are true, and only (b)
  is a defect in the engine. I chose to make (b) measurable first, because the
  owner should never have to find it by looking.
- **Questions asked:** Asked two, both answered. (1) Should the fill gate be its
  own task or folded into the filler rebuild? — own task first, so the filler has
  a number to hit. (2) Fix the engine's bugs before the visual overhaul? — the
  owner deferred to the reasoning; the reasoning below keeps contract and
  measurement defects ahead of the overhaul and leaves the allocator's behaviour
  to its replacement.
- **Beyond the ask:** the owner asked why pages look empty. A top professional
  would answer with the number the engine refused to print: `page_check.py`
  raises `page_fill` at `severity="warn"` and skips continuation pages entirely,
  so an abandoned story leaves half a sheet and no gate notices. The instrument
  is worth more than the diagnosis.
- **Raw material:** `backend/app/composition/page_bounds.py` (`STRIP_ROWS = 4`,
  the soft bottom), `backend/app/composition/page_check.py:243` (the warn and the
  continuation skip), the emitted documents in `.out/editions/`, and the pages
  A7-A15 the owner saw.
- **Method and tools:** read fill from the emitted document, so the report cannot
  disagree with what the reader draws; report per experiment and per page; print
  it in the run summary and show it in the dashboard.
- **Independent proof:** the emitted document is the source, and the dashboard
  reads the same `index.json` field; a test pins the arithmetic (a six-row page
  is short, a 36-row page is not, the last page is exempt).
- **Rewritten ask:** "Report page fill for every experiment, in the run output
  and in the dashboard, so an under-filled page is visible without a reviewer
  finding it by eye."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `page_fill()` in `emit.py`: read used rows per page from the document, exempt
   the paper's last page, count continuation pages.
2. Record it in `index.json` per experiment.
3. Print one fill line per experiment in `make workbench`.
4. Show a fill card in the workbench dashboard, with the short pages listed.
5. Tests: the arithmetic, the soft bottom, and the index field.

## Progress
- 2026-11-08: done in one pass. `page_fill()` reports, for the committed corpus:
  `shapes` 15 pages, 10 short, 358 blank rows (310 before the last page);
  `production-solver` 11 pages, 7 short, 169 blank (136 outside the last page);
  `dispatch` 9 pages, 5 short, 127 blank (106). The production number is the
  finding: today's own solver leaves seven sheets short and no gate says so.
- 2026-11-08: fill is reported, not enforced. `make workbench` stays green while
  the filler (TASK-DK0191) is written; that task flips it to a failure.

## Recall
### 2026-11-08T05:19:20+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `scripts/composition_workbench/emit.py` — `page_fill()`, recorded in the index
- `scripts/composition_workbench/run.py` — the fill line in the run summary
- `frontend/src/routes/workbench/+page.svelte` — the fill card
- `scripts/composition_workbench/README.md` — what fill proves

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make workbench-test
  result: pass — 43 tests
- kind: command_ran
  command: npx svelte-check --threshold error
  result: pass — 0 errors
- kind: criterion_met
  criterion: every experiment reports how much of each page it used
  evidence: `make workbench` prints "page fill:" and one line per experiment
- kind: criterion_met
  criterion: a sheet of air is visible without a reviewer finding it by eye
  evidence: dashboard "How full the pages are" card, from `index.json`

## Blockers
- none

## Terminal Status
- **Current state:** done and green; fill is reported per page and per experiment.
- **Next action:** TASK-DK0191 rebuilds `shapes` as a filling strategy and turns
  fill into a failure for it.
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
