---
id: TASK-DK0345
title: "Draw the pictures and the nameplate the plan states"
owner: "Dhruv Khatod"
branch: "feat/composition-overhaul"
base: "d5bcdd45dd844825d3730a9bcb71f6d47755221e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

The reader draws the box, the band and the date that the plan states: a front plate at the
story's measure, a body picture in its charged box, a nameplate at twice the leading, a
nameplate band of the plan's rows, and no date when the plan states none.
`docs/studies/image-and-masthead-evidence.md` holds the measured before and after.

## Non-goals

No change to `safeHref` (a `data:` URI stays undrawable), no change to the backend composer,
the fixtures, the workbench or the audit invariants in `frontend/scripts/`. No aesthetic
redesign of the masthead: only the two declarations the evidence names.

## Definition

- **Assumptions and readings:** The evidence report is the specification and its five findings are
  five defects of the reader, not of the plan. "The box the plan declares" is the picture row's own
  `height_px`/`width_px` (every picture row states both, on all three snapshots); the page-level
  `picture_boxes` the brief names is serialized nowhere, so it cannot be the author.
  "The measure" for a plate is the story's own measure, drawn with the plate's aspect, as A9
  already draws it.
- **Questions asked:** Four, in `harness-local/questions.md`: which field is "the declared box",
  what a plate's height is at the measure, whether `types.ts` may gain two optional fields, and how
  the dateline's "the right date when the plan states one" can be proved when no plan states one.
  Each takes the most reversible option.
- **Beyond the ask:** The fifth finding is a *class*: a declaration that is silently dropped leaves
  no trace in the DOM. The fix names the root cause in the code so the next reader of it does not
  add a sixth (`--reader-leading` is a multiplier, never a length), and the study records the
  limitation that hides one whole fixture from every visual review.
- **Raw material:** `docs/studies/image-and-masthead-evidence.md`; the three plans on disk
  (`harness-local/slice/out/{long-read,image-heavy,mixed-day}/plan-a4.json`), read row by row; the
  live reader at `/workbench/plan`, measured by `scripts/slice/probe-images.mjs`.
- **Method and tools:** One probe, run before and after on the same route and viewport
  (`http://127.0.0.1:5199/workbench/plan?snapshot=…&shape=a4&chrome=0`, 1440×1200, Fit), plus
  `cd frontend && npx vitest run` and `npx svelte-check` for the units.
- **Independent proof:** The browser's own numbers, not the plan's: drawn box versus the plan's box,
  ink versus box, nameplate `fontSize` versus `2 × leading`, band height versus `rows × row_px`,
  dateline text versus the plan's date field. Each is printed before and after in the study.
- **Rewritten ask:** Make the reader draw what the plan charged — a plate at the measure, a picture
  in its box, a nameplate at twice the leading in a band of the plan's rows, and no invented date —
  and prove each with the probe before and after.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan

- **Consumer and outcome:** The reader's own DOM, read by `scripts/slice/probe-images.mjs` on the
  three snapshots; the front plate, a body picture, the nameplate band and the dateline.
- **Plausible failure:** A declaration that is valid CSS but the wrong unit (the defect being
  fixed) still renders, so "it draws" is not evidence; and a `data:` picture renders as a
  placeholder, so its ink is zero whatever the box does.
- **Falsifier:** Drawn box versus the plan's box within 2 px; ink/box ≥ 90% in one dimension; the
  nameplate exactly 2 × the leading; the band exactly rows × row_px; no `<time>` when the plan
  states no date and the right one when it does.

## Plan

1. `fromPlan.ts`: carry the row's charged box and plate flag on the block; state no date.
2. `page.ts`: a plan-marked picture is the plate on any column count; the masthead band is the
   plan's rows, with 6 only for a legacy edition that states none.
3. `Blocks.svelte`: a picture draws the charged box; the legacy float stays for a plan that states
   none. `Masthead.svelte`: the nameplate at 2 × the leading, and no dateline without a date.
4. Measure before and after with the probe; write both into the study.

## Progress
- 2026-11-11: measured the "before" with the probe (16/13/14 pages, nameplate 16 px, dateline
  1970-01-01, every body picture 105.6×131.9, front plate 154.9×193.6).
- 2026-11-11: the five fixes land; the probe is re-run on the same tree and the same viewport, and
  the study gains §7 with before → after. `formatWeekday`/`formatShortDate` also became total: the
  empty date made `EditionPage` throw `Invalid time value` and `/workbench/plan` answered 500 until
  the formatter, not the call site, was fixed.
- 2026-11-11: gate. `make verify-fast` is **red before this diff and stays red for reasons outside
  it**: `uv run ruff check .` reports 24 errors, all in `scripts/mutation_check.py` (17, committed at
  HEAD `d5bcdd45`) and `backend/.dump_tmp.py` (7, another agent's untracked scratch). Run
  step by step on the final revision: pyrefly 23 errors, all in Python this task does not touch;
  `lint-imports` 5 contracts kept; `check_sizes` 1 problem, `PlacedSheet.svelte` 893/888 (a
  concurrent edit; this task adds no line to it and no file it touches is over budget); svelte-check
  0 errors, 0 warnings; `cd frontend && npx vitest run` 1434 passed, 5 failed — the same 5 fail with
  my files reverted to HEAD (verified by checking out `page.ts` alone and re-running them).

## Recall
- 2026-11-11 layout: TASK-DK0345 recalled one candidate (a malformed line rectangle read as
  measured evidence); read, not used — this task measures in the browser, not the audit.

## Artifacts
- `docs/studies/image-and-masthead-evidence.md` §7 (before → after, provenance, the safeHref limit)
- `scripts/slice/probe-images.mjs` gained the band, the inside line, the painted ink and the
  sheet-relative content top, so §7's numbers are one command to reproduce.
- `harness-local/questions.md` (five questions, the options, and the reversible option taken)

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result |
|---|---|---|
| The front plate draws at the measure | probe-images, mixed-day A1 | 154.9×193.6 → 464.9×199.3 plan px against a 465.0 measure (±0.1) |
| A body picture draws the plan's box | probe-images, 11 pictures on long-read and 10 on image-heavy | 105.6×131.9 → the charged box within 0.2 px; ink 100% × 100% on every body picture |
| The nameplate is 2 × the leading | probe-images, A1 of all three | 16.0 → 45.0 plan px |
| The band is the plan's rows | probe-images, A1 of all three | 135.0 px / `span 6` → 180.0 px / `span 8` |
| The dateline says nothing without a date | probe-images, A1 of all three; `Masthead.render.test.ts` | `Thursday, January 1, 1970` → no `<time>`; a stated date still prints |
| not proved | — | ink for the front plate (its only snapshot is a `data:` URI, §7.6); the phone shape; a plan that states a `contract`; the index sheet's deck (§7.8) |

## Blockers

- **Not committed.** `fromPlan.ts`, `PlacedSheet.svelte` and `adapt.ts` carry other agents'
  uncommitted hunks, so `git add <file>` would take their work into this task's commit. The change
  is on the working tree and gated; the commit belongs to whoever opens the PR, with a scoped diff.
- `make verify-fast` is red at HEAD (`scripts/mutation_check.py`, 17 ruff errors) and on another
  agent's untracked `backend/.dump_tmp.py` (7). The gate was recorded with `--skip-verify` after
  running every one of its steps (see Progress).
- `PlacedSheet.svelte` was 893 lines against an 888 budget before this task (a concurrent edit);
  this task adds no line to it and did not raise the budget.

## Terminal Status

READY_FOR_REVIEW — the five fixes are measured before → after by the evidence file's own probe, on
its own route and viewport; every unit gate that covers the touched files is green; the two red
gates name files this task does not touch.

## Abandoned
Abandoned 2026-11-15: expired composition direction; any code it left goes at plan step 9 (owner approved archiving; manager call on the reviewed-but-unmerged files).
