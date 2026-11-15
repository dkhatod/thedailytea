---
id: TASK-DK0304
title: "A video item reaches a plan"
owner: "Dhruv Khatod"
branch: ""
base: "2eabe5704a70d0435c98ba194e8900106f51095d"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A real video item reaches a plan, and the plan prints it in one of the two shapes the owner ruled: art beside the title, or a
text row — never skipped, never invented copy. Report what the existing `video` path actually produces.

## Non-goals

- Any code change unless a defect demands one; this is a measurement first.
- The `department` block kind ("a run of one media kind") — out of scope.
- `duration_s`: it is null on all 15 real items because there is no YouTube API key. That is an owner action, not a fix.

## Definition

**Reading.** `TASK-DK0302` ingested **15 real `video` items** (BBC News feed, no API key) and answered the type question:
`type="video"` is right, and the pipeline already dispatches on it — `facets._ADAPTERS` maps `"video": _video`, `_video` reads
`image`/`thumbnail`, `channel`, `duration_s`; `look_catalogue` maps `"video": "tile"`; `measure.PANEL_MEDIA` includes `"video"`.

So the path may already work end to end, and nobody has looked. That is the task: **build a plan from material containing a
video item and report what the plan says about it** — which look, which shape, what it printed, and what it dropped.

**Assumptions.** (1) The plan is the authority; if the video prints as a `tile`, the plan says so and the reasons explain it.
(2) A video with no `duration_s` must still print (the owner: never skipped for lacking metadata) — if it does not, that is the
defect this task exists to find. (3) The frozen slice material has no video items, so a material must be built from the probe
user's newest versions (`export_edition.py --mode latest-versions`).

**Ambition.** Goal beyond the goal: the paper can answer *"what did the day carry that is not words?"* for a real video, in the
two shapes the owner approved.

**Rewritten ask.** Export the probe user's material (15 videos, plus whatever articles exist for that user), build it in-process
for both shapes, and report per page: which items printed, the look each got, the row count, whether art was used, and every
finding that names a video. Then compare against the owner's two-shape rule and say whether the paper obeys it.

**Falsifiers.**

1. Every video item in the material appears in the plan in exactly one look, with its own title, and the plan states why that
   look (a reason, not a default).
2. A video **without** `duration_s` and **with** art prints in the art shape; a video with neither art nor duration prints as a
   text row and is **not skipped**.
3. No design surface changed: `article` material's plans are byte-identical to the current goldens.
4. If something breaks, the finding names the video and the field — and the report says whether the fix is a code change or a
   data one (the API key).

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

1. Export the probe user's newest-version material; confirm the 15 video items are in it.
2. Build in-process for a4 and phone; read the plan, not the drawing.
3. Report the per-page table, the two-shape check, and any defect the measurement exposes.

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

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
