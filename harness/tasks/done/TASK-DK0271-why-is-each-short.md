---
id: TASK-DK0271
title: "Why is each short page short: a pacing diagnosis"
owner: "Dhruv Khatod"
branch: ""
base: "c933fa7f096ae817539d717cfb139160296041d3"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Every conspicuously short page in the frozen `long-read` A4 material has a **named cause**, measured in the browser
rather than inferred from the plan: material exhausted, a boundary, a deferred picture, a split paragraph, a role
reserve, or an unnecessary device. The diagnosis decides whether the banker is the right fix for each case.

## Non-goals

- Fixing anything. This task produces the diagnosis; the fixes are chosen after it.
- Padding a sparse day. `sparse` A4 is one page at 72% planned headroom and that may be correct; a short page is not
  inherently wrong.
- Editing another agent's in-flight files (`pagination.py`, `segments.py`, `contract.py` are owned this round).

## Reviewed visually, 2026-11-11 — the banker is now the top of the queue

A reviewer opened the slice at a 1500px viewport and named what the gaps *are*:

> "It reads like content stopped partway down a fixed sheet. The difference matters: the empty areas are not creating
> emphasis or rest because the story continues immediately on the next page."

And the sentence that sets this task's bar:

> "Fixing column fill may improve some ragged bottoms, but it cannot by itself make an underfilled page feel complete. The
> page needs a **decision about what belongs in the remaining space and whether it belongs on this page at all** — preserving
> reading order, legibility and truthful attribution, not stretching type or inserting repeated furniture to hit a fill
> percentage."

So the banker is not a fill algorithm. It decides, per page end: **pull the following material forward, push a block back, or
state that the page ends here and why** — and never to a percentage. Its three visible outcomes, as the reviewer stated them:

1. **Opening** — the first page invites into the actual story (see `TASK-DK0314`: the promo run currently takes the second-best
   position and the page ends at 37%);
2. **Continuity** — a page that continues on the next page does not leave a conspicuous hole that suitable following material
   could have filled;
3. **Intentional exceptions** — a sparse page may stay sparse when the image, the ending or the pacing earns it, and then it
   must **look like a choice**: a stated reason, visible to a reader (`short-for-material`), not a failed fill.

## Definition

**Reading.** The reviewer measured two pages in a browser: A2 has about **675px** below its last visible content and A10
about **784px**, each inside an **881px** sheet. The manager's earlier table used `max_height − used_px` from the
manifest, which is *planned* headroom and includes furniture and margins — so it was a screening signal reported as a
measured fact. This task replaces the inference with a measurement and, more importantly, with a **cause per page**.

**Assumptions.** (1) The DOM surface (`scripts/slice/surface/slice.js`) is a standalone renderer, not the production
reader; the measurement is about geometry, and that is enough for a cause classification, but it is not a reader
verdict. (2) The balance rows in `manifest.json` exclude the close page, so any denominator names *pages represented in
the balance rows*. (3) The material is frozen, so one measurement round is reproducible.

**Ambition.** Goal beyond the goal: the edition can explain why a page is short in one sentence, the same way it
explains every break. Depth: use the browser's own numbers (last visible content boundary, content-area height), not
the plan's arithmetic. What a top practitioner would do: classify before fixing, and keep a sparse day honest.

**Rewritten ask.** For `long-read` A4 (and `sparse` as the honest-short control), measure each page's real blank space
at the foot in the browser, assign each conspicuously short page one cause from the fixed list, and rank the causes by
how much air they cost. Name the smallest credible fix per cause, and say which causes a banker would only conceal.

**Falsifier.** The table names a cause for every page whose measured blank space exceeds 15% of the sheet, each cause
is one of the six, and each measurement states the DOM element it was taken from. A page whose cause cannot be
determined is reported as `unexplained`, never as `banker`.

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
1.
2.
3.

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
