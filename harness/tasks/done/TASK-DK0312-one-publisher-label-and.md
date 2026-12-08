---
id: TASK-DK0312
title: "One publisher label, and never two in a row"
owner: "Dhruv Khatod"
branch: ""
base: "ccd15b17d1bf4f439070b12556ae67c762987585"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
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
- 2026-11-11: the label is now a sequence rule (`segments.one_label_a_page`) applied once over the
  assembled pages. `long-read` A4 goes from 4 labelled pages / 7 statements to 2 / 2, no adjacency,
  and a page that says nothing resets the rule so the rhythm alternates rather than stopping.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

**Where the label is decided.** Two functions, one place:

- `segments.label_for_page` / `region_label` still author *why* a run is labelled and *what* it says
  (`LABELS[KIND_CLOSING]`, one home); `plan.py`'s `_story` still marks the first row of a labelled
  run on a mixed page.
- `segments.one_label_a_page(pages)` is new: a **sequence** pass over the assembled page dicts,
  called once in `surface_plan` after every page's rows exist. It keeps the page-level chip where
  the page *is* the run (once, at the top) and drops the row marks that repeat it; on a mixed page
  it keeps the first row mark and drops the rest; and it drops the label on any page whose
  previous page already printed one. A page that says nothing resets the memory, so the next page
  may speak again — which is why the result alternates instead of stopping.

**Before and after, `long-read` A4** (`harness-local/freeze/long-read`):

| page | cols | before | after |
|---|---|---|---|
| 10 | 2 | chip *and* row mark on block 46 | chip only |
| 11 | 2 | row mark on block 7 | — |
| 12 | 1 | chip *and* row mark on block 8 | chip only |
| 13 | 2 | chip *and* row mark on block 11 | — |
| **total** | | **4 pages, 7 statements** | **2 pages, 2 statements** |

No two consecutive pages carry it (10, 12), no page carries more than one, and the 5-in-a-row the
owner read becomes 2 — the material between them still prints, unlabelled, because the label it
needs was just read.

**Falsifiers.**

1. *No two consecutive pages, and never two on one page* — the table above: pages 10 and 12 only;
   the two pages that had a chip **and** a row mark (the "two sentences back to back") now have one
   statement each.
2. *A tail's blocks still print, unchanged* — the body rows of every page compared before/after by
   text: identical, 56 rows.
3. *A page that is only publisher material still states it once at the top* — pages 10 and 12 keep
   their page-level chip and lose the row mark that repeated it.
4. *One home for the words, and `promo` still absent* — `LABELS[KIND_CLOSING]` unchanged;
   `test_composition_publisher_label.py` (including the `promo`-absent assertion) passes.

**The goldens.** Two phone shapes moved (`long-read` phone, `image-heavy` phone) and were re-pinned
with the reason in `_goldens.py`: those plans lost the repeated chip on consecutive closing pages.
The four A4 digests are unchanged, so the label rule changed no pagination.


## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| No page prints the label twice, and no two consecutive pages print it. | `long-read` A4 plan -> per-page chips and row marks | pages 10 and 12 only; 2 statements, was 7 | the private corpus changes; the rule is structural, the count is this snapshot's |
| A tail's blocks still print, unchanged. | plan before/after with the pass disabled -> body text per page | identical, 56 rows | the labels' *position* within a page is unchanged too, but only for the kept label |
| A page that is only publisher material states it once at the top. | pages 10/12 keep the chip, lose the row mark | 2 chips, 0 row marks | a page mixing two *different* publishers is still unlabelled (mixed), as before |
| The words have one home and `promo` stays absent. | `pytest backend/tests/test_composition_publisher_label.py` | passes, `LABELS[KIND_CLOSING]` untouched | none beyond this row |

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
- **Current state:** implemented; two phone goldens re-pinned for the reason recorded beside them.
- **Next action:** review. `pagination.py`/`placement.py` were not touched (banker agent's round).
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
