---
id: TASK-DK0354
title: "The plate draws the box the plan charged, not a fixed ratio"
owner: "Dhruv Khatod"
branch: ""
base: "e0716c2d0ef9b7f154907103c117f8e5df9b2b0d"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Every printed picture in the four snapshots fills its box: ink ÷ box ≥ 90% in at least one
dimension, and its drawn box keeps the source's aspect ±1% (no crop). The plate stops using a
ratio chosen before the picture arrived and draws the box the plan charged for it.

## Non-goals

No `cover` anywhere but a frozen contract, no change to `safeHref`, no change to the composer's
floor/defer rule, and no edit to `frontend/scripts/**` or `backend/**`.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** "The box must suit the image" is already in the plan: the picture
  row states `width_px`/`height_px`, derived from the picture's own aspect. The reader ignored it and
  used the role's ratio (`aspect-video`, `aspect-[21/9]`). So the fix is to read the number the
  composer wrote, not to measure the image in the browser or guess a shape.
- **Questions asked:** none needed — the brief states the choice rule and its two falsifiers, and the
  reviewer's caution ("I would not automatically change this to `cover`") settles the crop question.
- **Beyond the ask:** the brief's third branch ("deferred with its numbers") does not belong to the
  reader: `long-read` A5 prints a 657.5 x 28.5 divider below the floor because the plan says it prints
  whole, and deferral is `picture_sizes.box_for`'s verdict before the plan exists. Saying so is part
  of the answer; a reader that deferred would be a second author of the pagination.
- **Raw material:** the live reader's DOM on `long-read` (16 sheets) and `image-heavy` (16 sheets);
  the plans on disk, read row by row; `docs/paper-north-star.md` §material honesty; the reviewer's
  sentence verbatim.
- **Method and tools:** `scripts/slice/probe-images.mjs` (it already reads the ink and the box; this
  task adds nothing to it), `cd frontend && npx vitest run`, `npx svelte-check`.
- **Independent proof:** for every printed picture the browser's drawn box, its painted ink and the
  ratio of the two, plus the box's aspect against the source's — before and after, same route,
  viewport and camera.
- **Rewritten ask:** make a plate's box come from the picture's own aspect, as the plan already states
  it, so no photograph is letterboxed and none is cropped; prove it on every printed picture in the
  snapshots.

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
1. `StoryPlate.svelte`: draw the charged box, centred, `contain`; keep the role's ratio only where
   the edition states no box, and `cover` only where a frozen contract states its aspect.
2. `PlacedSheet.svelte`: hand the plate to it (net -8 lines, so the extraction pays for itself).
3. Measure ink and aspect per picture, before and after; record both in §8 of the study.

## Progress
- 2026-11-11: the reviewer's finding reproduced exactly: long-read A1 drew 439.9 x 188.5 with 141.6 px
  of portrait ink in it (32.2%). After: 181.3 x 240.3, ink 100% x 100%.
- 2026-11-11: 17 of 17 printed pictures at 100% x 100% ink; worst box-aspect deviation 0.13%; zero
  `cover`.
- 2026-11-11: `make verify-fast` is red on files this task does not touch: `ruff check .` reports 3
  errors, all `E501` in `backend/tests/_goldens.py` (committed and clean), and `check_sizes` reports 1
  problem, `backend/app/composition/intent/plan.py` 735/732 (another agent's). Every step was run
  separately and the frontend ones are green (svelte-check 0/0; check-sizes on this task's files:
  PlacedSheet 888/888, Masthead 42/43, Blocks 124/126, `StoryPlate` new).
- 2026-11-11: gate. `check_sizes` on this task's files: nothing over (PlacedSheet 888/888, unchanged:
  +1 import, -13/+9 lines). svelte-check 0 errors, 0 warnings. `npx vitest run`: 1 failure,
  `storedEdition.render.test.ts` "paints A3 as the edition's contents" — the same failure with
  `PlacedSheet.svelte` reverted to `HEAD`, i.e. it predates this task (a contents/folio regression in
  the recent composition commits); 1456 others pass.

## Recall
### 2026-11-11 layout: two candidates read, neither used
- `0dea14ae-5a71` (the slice build script rewrites ignored output under `--help`): not touched.
- INBOX candidates about malformed line rectangles: not used, this task measures pictures.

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

## Terminal Status

READY_FOR_REVIEW — both falsifiers measured on the live reader, before → after, in §8 of the study;
`cover` is used nowhere but the frozen-contract path; the two red gate steps name files this task
does not touch.

## Abandoned
Abandoned 2026-11-15: expired composition direction; any code it left goes at plan step 9 (owner approved archiving; manager call on the reviewed-but-unmerged files).
