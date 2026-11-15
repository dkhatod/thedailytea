---
id: TASK-DK0302
title: "A video item exists before a video block can"
owner: "Dhruv Khatod"
branch: ""
base: "81a85a4ff4eca6ca12a4d777155ce179751d066a"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Video items exist in the corpus with the fields a page would need — title, channel, duration, thumbnail, URL, published date —
so that a media block can be designed against real material instead of a imagined payload.

## Non-goals

- Any layout, block kind, look or reader change. The block model needs the data first.
- Deciding the shapes a media entry prints in (the owner's rulings exist: two shapes, never skipped for lacking art; the
  design work is `TASK-DK0252`).
- A new plugin. `plugins/youtube/` already parses duration, thumbnails, channel and title.

## Definition

**Reading.** The owner asked when YouTube links reach the paper. Measured:

| fact | value |
|---|---|
| `plugins/youtube/` exists and parses | `duration_s`, `thumbnails`, `channel_title`, `title`, publish times |
| item version types in the dev DB | `article` 18,646 · `event` 236 |
| payloads carrying `duration_s` / `thumbnails` / `channel_title` | **0 · 0 · 0** |

So the plugin is **installed and nothing has been ingested from it**, and the intent block model has no media kind — `department`
is documented as *"a run of one media kind"* with no such kind in existence.

**Assumptions.** (1) The plugin's own record shape is the evidence for what a media item can carry; if it parses duration, a page
can state it. (2) A media item is a *source* item, not a new item type invented here: use the type the plugin already emits, or
say which type it should emit and why. (3) Nothing prints differently for existing `article` material.

**Ambition.** Goal beyond the goal: the corpus can answer *"what did the day carry that is not words?"* — which is the question
`department` and the encounter work exist to answer.

**Rewritten ask.** Ingest one video source through the existing plugin, report the payload it writes (every field, with a real
sample), and say what a page would need that the payload does not carry. Do not invent a block kind.

**Falsifiers.**

1. At least one item version exists whose payload carries `duration_s`, `thumbnails` and `channel_title`, and the sample is
   pasted with its values (duration as seconds, thumbnail as a URL).
2. The item's `type` is stated, and if it is not `video`, the note says why reusing an existing type is right or wrong.
3. Existing material is unchanged: no `article` payload's `content_hash` moves, and no edition is composed.
4. The tabulated gap: for each field a media page would show (title, channel, duration, thumbnail, URL, date, description), the
   payload has it or does not — and the description field is marked **never printed** per the owner's ruling.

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

1. Ingest one YouTube source through the plugin (append-only; no edition composed).
2. Paste the payload sample and tabulate what a page would need against what exists.
3. Report the type question and the gap; do not touch layout.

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
