---
id: TASK-DK0328
title: "page.unbalanced compares two fields that are always equal"
owner: "Dhruv Khatod"
branch: ""
base: "1e392ecd4ca07f390052bff670e9a8e4b73ae6ec"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

`page.unbalanced` can never fire. Its guard compares two fields that are always equal, so the register carries a code
claiming a check the paper does not have — and the imbalance it names is the defect a reader sees.

## Non-goals

The finding's *policy* (what counts as unbalanced, and the `close` exclusion) and the findings the
contract already emits. Not `furniture.page_grid` or `derive_body_grid`: they are the measure's one
author and the guard now reads them. Not the stance pin (`stance.owner-pin`): `voice.py` is the box
agent's. Not `remainder_use`: it is computed in `plan.py`, after the contract, so binding the
finding to it stays the amendment's open half (named below rather than claimed).

## Definition

- **Assumptions and readings:** `page.unbalanced` states a real defect — a page whose body does not
  use the width its box allows — and its *comparison* is the bug, not its policy. Measured on the
  only two boxes the engine builds: A4 `text_w` 657.6 = `content_w` 657.6, phone 358 = 358, so
  `content_w - text_w > 1` was never true. The field that narrows is the width the body **draws**
  at, `furniture.page_grid(box, role, number).measure_w`: the stance's capped single-column measure
  on a one-column page (465.0 of 657.6 on A4), and the whole content box once the stance asks for
  two columns (`derive_body_grid` returns `content_w` exactly for n>=2). Read "the measure" as that
  number, and "the box" as `PageBox.content_w`, which is edition-wide and unchanged.
- **Questions asked:** none needed — the owner's instruction named the field, the policy to keep and
  the four falsifiers. Two consequences were decided here and are named in the report: the param
  `column_px` became `measure_px` (it now names the measure, and nothing read the old key), and the
  register's mutation test needed a new victim because the sweep's domain is `missing`.
- **Beyond the ask:** the register row was the *symptom* — a code claiming a check the paper did not
  have. So the table of `measure_w` against `content_w` for every page of two stances on two shapes
  is recorded below, because the next dead guard will be found by the same question ("what would
  make this true?") rather than by reading the code again.
- **Raw material:** `contract.py`'s `unbalanced` list; `geometry.PageBox` (`text_w`, `content_w`,
  `measure_w`); `placement._body_grid` (sets `columns`, `gutter`, `measure_w`); the two stances
  (`broadside` columns 2,3,4; `field-notes` columns 1,2) and `stance/measure.py::derive_body_grid`.
- **Method and tools:** A/B in an isolated `git worktree` at HEAD: the same test selection with
  HEAD's `contract.py` and with mine, diffed — 21 failures both sides, **zero new, zero fixed**.
  Mutation by hand in the same worktree: the comparison deleted, falsifier 1 red, restored, green.
- **Independent proof:** the paginator's own numbers, not a stub: the table below is produced by
  `build_intent` on the same story, and the columns differ only because the stance does.
- **Rewritten ask:** point the guard at the width the body draws at, prove it fires on a one-column
  A4 reading page with both widths, prove it does not fire where the body fills the box or on the
  `close` page, prove the branch is load-bearing by deleting it, then move the register row to
  `exercised` naming the test.

**Falsifiers.**

1. A reading page whose body grid is narrower than its content box carries `page.unbalanced` with both widths in params.
2. A page whose body fills its content box does **not** fire.
3. A `close` page still does not fire (the existing exclusion is deliberate).
4. **Mutation**: delete the branch and falsifier 1 goes red; restore and it goes green.
5. The register row moves from `missing` to `exercised` with the test named.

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

1. Read `contract.py`'s `page.unbalanced` and `derive_body_grid` before changing either; the file is the pin agent's until it
   lands, so this waits for a quiet `contract.py`.
2. Change the comparison, not the policy.
3. The four falsifiers plus the register flip.

## Progress
- 2026-11-11: the guard now compares `furniture.page_grid(page_box, page.role, page.number).measure_w`
  with `page_box.content_w` — the same author the plan asks for `pages[].grid`, so the finding and
  the grid cannot disagree. `contract.py` is 1233/1239.
- 2026-11-11: measured, per page, both stances and both shapes (a 34-block story, field-notes and
  broadside):

  | stance | shape | page | role | cols | measure_w | content_w | remainder | fires |
  |---|---|---|---|---|---|---|---|---|
  | broadside | a4 | 1 | front | 1 | 465.0 | 657.6 | 192.6 | yes |
  | broadside | a4 | 2 | reading | 2 | 657.6 | 657.6 | 0.0 | no |
  | broadside | a4 | 3 | close | 1 | 465.0 | 657.6 | 192.6 | no (excluded) |
  | broadside | phone | 1-5 | all | 1 | 358.0 | 358.0 | 0.0 | no |
  | field-notes | a4 | 1 | front | 1 | 465.0 | 657.6 | 192.6 | yes |
  | field-notes | a4 | 2-3 | reading | 1 | 465.0 | 657.6 | 192.6 | yes |
  | field-notes | a4 | 4 | close | 1 | 465.0 | 657.6 | 192.6 | no (excluded) |
  | field-notes | phone | 1-5 | all | 1 | 358.0 | 358.0 | 0.0 | no |

- 2026-11-11: register row flipped to `exercised`. Consequence found and fixed: the sweep's domain is
  `missing`, so `test_the_sweep_names_the_row_it_loses_an_emitter_for` could no longer use
  `page.unbalanced` as its victim (it moved out of the domain) — the victim is now
  `stance.roles-refused`, still `missing` and still emitted.
- 2026-11-11: `harder` finding, not mine: `test_every_code_the_emitters_name_is_registered` fails on
  `excluded.sponsor-banner (image_rules.py)`, a code another writer's new module emits and the
  register does not hold. It is the only new failure in the composition selection and it names
  their file.

## Recall
### 2026-11-11T17:42:27+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/composition/intent/contract.py` (the guard), `backend/tests/test_composition_unbalanced.py`
- register: `backend/app/composition/intent/vocabulary.py` row + docstring, and the mutation test's
  victim in `backend/tests/test_composition_vocabulary.py`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The old guard could never fire, and the record says why. | `tests/test_composition_unbalanced.py::test_the_old_guard_compared_two_fields_that_are_always_equal` | `text_w == content_w` on the A4 box, `measure_w` 465.0 < 657.6 | the phone box is asserted in another test, not in this one |
| A one-column A4 reading page fires with both widths. | `test_a_reading_page_set_narrower_than_its_box_reports_the_widths_it_left` | `measure_px` 465.0, `content_px` 657.6, `remainder_px` 192.6 on the reading page's number | one story shape; a mixed page is not asserted |
| A page whose body fills its box does not fire. | `test_a_reading_page_whose_body_fills_its_box_does_not_fire` | broadside A4 page 2 (2 columns, 657.6/657.6) absent from the findings | the front page of that fixture *does* fire (one column by role) and that is deliberate |
| A `close` page never fires. | `test_the_close_page_never_fires_even_when_every_other_page_does` | field-notes A4: pages 1-3 fire, page 4 does not | nothing else asserts the exclusion |
| The branch is load-bearing. | isolated worktree, comparison deleted by hand -> `pytest tests/test_composition_unbalanced.py` | 2 failed, 3 passed (falsifiers 1 and 3); restored -> 5 passed | the mutation is not committed as a test; it is a recorded manual run |
| The change regresses nothing. | `git worktree` at HEAD: `pytest -k "composition or compose"` with HEAD's `contract.py` vs mine | 21 failures both runs, `comm` diff empty: 0 new, 0 fixed | the corpus-absent tests skip in that checkout; the real tree's 29 failures are other writers' |
| The register says the check exists because it does. | `pytest tests/test_composition_vocabulary.py` | 7 passed, 1 skipped; the one failure names `excluded.sponsor-banner (image_rules.py)`, another writer's | a witness artifact for the new finding is not added: the witness column belongs to the register |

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
- none for this change. Two things it does not do, named rather than hidden: the ADR-0072 amendment's
  "bound to the page's own `remainder_use`" half is still unimplemented (that field is computed in
  `plan.py`), and `excluded.sponsor-banner` needs a register row from whoever is adding
  `image_rules.py`.

## Terminal Status
- **Current state:** the guard measures the drawn width; five falsifier tests; the register row is `exercised`.
- **Next action:** the amendment's `remainder_use` half, and the sponsor-banner row, are follow-ups.
- **PR:** opened from this branch (`feat/composition-overhaul`).
- **Merge commit:** none yet.

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction; any code it left goes at plan step 9 (owner approved archiving; manager call on the reviewed-but-unmerged files).
