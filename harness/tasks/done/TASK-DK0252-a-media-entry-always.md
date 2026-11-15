---
id: TASK-DK0252
title: "A media entry always prints, in one of two shapes"
owner: "Dhruv Khatod"
branch: ""
base: "39cff41269021bfb24f6b6570d23ecaa8d099ce5"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A media entry always prints, in one of two shapes: **with art** (thumbnail, title beside it, duration and channel when
 the source stated them) or **as a text row** (title and the stated metadata). It is **never skipped for lacking art**. Done
 means both shapes exist, the choice is recorded with its reason (`art` / `no-art` / `space`), the reader has a
 `thumbnails: auto | always | never` preference whose default is `auto`, and a media-heavy day prints every entry it has.

## Non-goals

No playback, no metadata we did not read, no video description ever (the owner's ruling). No new reader surface beyond the
 one setting; no per-source template.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner's ruling: YouTube can be shown several ways (thumbnail, title beside it, time),
  configurable — sometimes no thumbnails — by preference and by space, with a dynamic default; and *"it's important not to
  just skip media entries"*. So the guard is a **two-shape** entry plus a **setting with a good default**, not a template
  per source.
- **Questions asked:** the owner answered the presentation question directly. This task answers the one they left open —
  **who decides in `auto`** — in the Plan: the composer, by space, with the reason recorded, because a dynamic default
  without a recorded reason is the over-claim class in a nicer coat.
- **Beyond the ask:** a professional would make the text row a **first-class shape, not a degraded one**: title, the stated
  metadata, and a destination link, typeset as a proper row so a day without art still reads as a paper rather than as a
  list of failures. Use the existing `row` look and charge it honestly.
- **Raw material:** `looks.py` (`tile`, `row`, and what each needs), `composition/capability.py` (`art` as a field),
  `frontend/src/lib/reader/settings.ts` (the preference shape: `textSize`, `onLadder`, coerced per field),
  `frontend/src/lib/reader/ReaderSettings.svelte`, `PlacedSheet.svelte` (how a `row` draws), the profile's
  `printable_pictures`, and the owner's rulings in `harness-local/agent-workflow/material-native-encounters.md`.
- **Method and tools:** two shapes, one look each (`tile` when art is present and the page affords it, `row` otherwise); the
  setting coerced like the others; the plan records which shape and why; a media-heavy fixture proves nothing is dropped.
- **Independent proof:** four falsifiers: (1) an art-only day prints a cover-led entry and **loses no entry** (count in =
   count printed + count held, named); (2) the same day with `thumbnails: never` prints every entry as a text row and still
  loses none; (3) with `auto` and a narrow page, the plan records `space` as the reason and the entry still prints; (4) a
  media entry with no duration prints without one rather than "0:00".
- **Rewritten ask:** "Make a media entry print in two honest shapes — cover-led when there is art and room, a proper text
  row otherwise — never skip one for lacking art, and give the reader a thumbnails preference whose `auto` reason is
  recorded."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Write the two shapes' row charges down before code (a `tile` costs what a tile costs; a `row` what a row costs).
2. Draw both shapes on a real media fixture; assert every entry appears exactly once across printed + held.
3. Add `thumbnails: auto | always | never` to the reader settings, coerced like the others, default `auto`.
4. In `auto`, the composer decides by space and records `{shape, why}` on the placement.
5. Four tests as above; then the reader's own settings test.


## Progress
- 2026-11-11: opened from the owner's ruling. Two shapes and a preference, not a template per source.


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

- **Corrected by the owner (Q99):** no cap on shelves and no adjacency rule. A limit is legitimate only when it is
  capacity, an explicit setting, or a refusal with a reason; "two shelves" was none of the three. A sparse day
  prints every shelf it has, and consolidation happens only when capacity forces it, recorded as `page.condensed`.

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
