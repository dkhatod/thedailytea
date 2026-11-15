---
id: TASK-DK0282
title: "A quoted paragraph is measured by its quote, not its lines"
owner: "Dhruv Khatod"
branch: ""
base: "228aec1e0d7a526b3c6ba46a2bde53dca77c09ec"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A paragraph that carries a pull quote is measured at its own height, everywhere the paginator asks how tall it is: the
balance predicate, the short-page findings, and the "is this a text row" checks.

## Non-goals

- Changing the pull quote's placement or height (`repeat_cost`).
- The banker (`TASK-DK0271`), the air diagnosis (`TASK-DK0281`), or the balance move's records (`TASK-DK0280`, landed).
- Rebuilding the surface: the proof is a unit test on heights.

## Definition

**Reading.** Found by the agent that fixed the balance move's records, while reading numbers that did not add up.
`paginate()` builds `by_block = {item.block: item for item in ...}` and `_with_devices` appends an
`Item(source_block, "device", ...)` to the same stream, so for **any block that carries a device, `by_block[block]` is
the device**, not the paragraph. Therefore:

- `by_block[block].height` returns the **quote's** height (40.0) where a caller wanted the paragraph's (120.0) — this is
  exactly why the pre-fix balance charge subtracted 40 instead of 120 (`TASK-DK0280`'s `750 == 450`);
- `_text_lines` counts a quoted paragraph as **1 line** (measured: `by_block[2] kind = device, height 40.0, lines seen =
  1`).

It feeds the balance predicate, `pagination.short-page`, `pagination.front-short` and every `_text_lines` check, so a
page holding a quoted paragraph is measured as though the paragraph were one line. That under-measures tall pages and
over-measures how much room is left — a plausible contributor to the air the owner sees on pages that carry a quote.

**Assumptions.** (1) One block can produce two rows: the text row and the device row, and a lookup by block id must
distinguish them. (2) The device row is not a text row for line counting. (3) Nothing here changes what prints; it
changes what the paginator believes it printed.

**Ambition.** Goal beyond the goal: no lookup in the paginator can silently answer with the wrong kind of row — the class
that produced both `TASK-DK0280` and this.

**Rewritten ask.** Make the height and line lookups ask for the kind they mean, add a test that a quoted paragraph is
measured at its paragraph height and its real line count, and show which findings change on the frozen material.

**Falsifiers.**

1. A page holding a quoted paragraph: the block's measured height is its paragraph height (not the quote's), and its
   line count is the paragraph's — asserted through the same call sites the paginator uses, not by re-deriving.
2. A block lookup by id cannot return a device row where a text row is meant, or the type makes it impossible (say which).
3. The frozen material's `pagination.short-page`, `pagination.front-short` and balance-predicate outcomes are reported
   before/after, with the pages that change named.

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

1. Reproduce both wrong answers (`height`, `_text_lines`) on a quoted block.
2. Split the lookup by kind — the smallest change that makes the wrong answer unrepresentable.
3. Assert the two falsifiers on the call sites, then report the frozen-material deltas.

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
