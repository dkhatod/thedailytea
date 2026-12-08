---
id: TASK-DK0305
title: "A media item places, and its art prints"
owner: "Dhruv Khatod"
branch: ""
base: "f4ff90d6643275111cd2f916af3dd5314fb183c6"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A media item places on a page instead of aborting the edition, and its **art prints**. A run of videos reads as media entries in
the two shapes the owner ruled, not as full stories with no picture.

## Non-goals

- `duration_s` — null on all 15 real videos without a YouTube API key. Owner action.
- The `department` block kind ("a run of one media kind"). It is the third gap and it comes after these two.
- Any change to `article` plans: the six one-item goldens must not move.

## Definition

**Reading.** `TASK-DK0304` measured the real path with 15 ingested videos and it does not work, in two ways:

1. **A media item with no paragraph blocks the edition.** Six of the 15 have an empty body, and `build_intent` raises
   `ContractError: item 'item-00' has no paragraph blocks to print` (`placement.py:85`). Not "skipped" — **refused**, so the
   whole material is unplannable. A video's text is its description, and a video without one is still a video.
2. **The thumbnail never prints.** With the six removed, both shapes build and **0 of 29 content pages carry a picture** —
   `pictures=0` everywhere. Every video prints as its own full-body `lede` under its own title; `look_catalogue["video"] =
   "tile"` is never reached, because **an item's `image` never becomes a drawn picture**.

So the media path is not "two shapes" away: it is a raise and a missing path away. The `media@1` contract is sound; the pipeline
under it has no media→picture route at all.

**Assumptions.** (1) A media item with no body is a legal item, not an error: it places as a media row carrying title, art and
attribution. (2) The item's own `image` is the art a row draws — the same `Facets.art` that `facets._video` already reads.
(3) A picture on a page is the paginator's decision and is charged; a media row's thumb is small and is part of the row, not a
plate. Say which of those two it is; the ruler matters for `picture.*` findings.

**Ambition.** Goal beyond the goal: a day of video is a page a reader can scan — thumbnail, title, channel — rather than twelve
summaries of videos with no pictures.

**Rewritten ask.** Make both paths work: an item with no paragraph places as a media row (no raise), and its `image` becomes a
drawn picture with its shape and charge recorded. Then measure the 15-item material again and report the two-shape verdict.

**Falsifiers.**

1. The 15-item material **builds** on both shapes, and no item raises.
2. At least the videos with `image` print **one picture each**, with a recorded shape and a charge; `pictures=0` is gone.
3. A video with **no** image and no duration still prints, as a text row, and is never skipped.
4. The six one-item goldens are **byte-identical** — this is a media path, not a rewrite.
5. The two-shape verdict is restated from the plan: how many rows took the art shape, how many the text row, and what a reader
   would see on the front.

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

1. Reproduce both defects from the 15-video material.
2. Place a bodyless media item as a row; route the item's image into the picture path with its shape and charge.
3. Re-measure both shapes; report the two-shape table and the goldens.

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
