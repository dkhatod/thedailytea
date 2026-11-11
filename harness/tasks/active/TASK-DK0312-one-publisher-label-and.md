---
id: TASK-DK0312
title: "One publisher label, and never two in a row"
owner: "Dhruv Khatod"
branch: ""
base: "ccd15b17d1bf4f439070b12556ae67c762987585"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

"Also from this publisher" prints **once** where it applies — never twice, never two in a row, never twice on one
page.

## Non-goals

- Whether a kept publisher tail prints at all (it does, by `DK0288`).
- Any change to the exclusion rule or to what a run keeps.

## Definition

**Reading.** The owner, reading `long-read` A4: *"there are two sentences back to back saying Also from this publisher on
12/16."* Measured on the plan:

| page | `material_label` | block | columns |
|---|---|---|---|
| 10 | Also from this publisher | 46 | 2 |
| 11 | Also from this publisher | 7 | 2 |
| 12 | Also from this publisher | 7 | 1 |
| 13 | Also from this publisher | 8 | 2 |
| 14 | Also from this publisher | 11 | 2 |

Five labels on five consecutive pages — each is a **different item's** closing run (block indices are per item), so each
label is individually true and together they read as a stutter. The label's purpose (`DK0288`) was to stop the paper
claiming the article wrote a publisher's promo; five in a row stops telling a reader anything.

**Assumptions.** (1) The label belongs to a **run**, and one label may cover consecutive labelled runs on the same page. (2)
A label is a **page-level statement** where the page is entirely publisher material, and a **row-level mark** where the page
is mixed — the rule `DK0288` established. (3) Repetition is the defect, not the label.

**Ambition.** Goal beyond the goal: every label a reader meets is the first one for the material under it — a mark, not a
chant.

**Rewritten ask.** Emit at most one label per page, and never two adjacent labels across a page break: if the runs are
consecutive (same publisher, no other material between them) one label covers them; if the page is mixed, the mark goes on
the first row of the first labelled run only.

**Falsifiers.**

1. `long-read` A4: no two consecutive pages both carry the label, and no page carries more than one.
2. A tail's blocks still print, unchanged in content and order.
3. A page that is only publisher material still states the label once, at the top.
4. The words still come from one home (`LABELS[KIND_CLOSING]`), and the existing `promo`-absent assertion holds.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan

1. Reproduce the five labels from the plan; find where `material_label` is set per run.
2. Make it one per page and one per consecutive group; keep the row-level mark on a mixed page.
3. Assert the four falsifiers on all four snapshots.

## Progress
- <date>: <what happened, what was decided>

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
