---
id: TASK-DK0336
title: "the doors open in the product reader, not only the slice"
owner: "Dhruv Khatod"
branch: ""
base: "7483415fbf93ad8bd9cf31716e82c58cb571e97b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A door opens **in the product reader**: a held story is reachable by keyboard and by click, from a page the product actually
draws, and it still opens from the archive.

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** The doors are built where the values are right and drawn where the product cannot see them. `briefs.py` derives the
title, the source's own summary and its URL — material honesty held. But the plan puts the door rows on the **close page**, the
adapter builds items **from page regions**, and a close page has **no regions** — so `fromPlan.ts` treats it as empty and the
product reader draws nothing there. The slice surface renders the links; **the product does not.**

**Assumptions.** (1) The close page must be drawable as a page with rows, not only as a masthead — this is the same
`pages-without-rows` gap ADR-0082 §3 records, and the doors are the first thing it costs. (2) A held story is the only case
today (`held.needs-block`); every other hold or exclusion is a **separate** question and must not be silently expected to produce
a door. (3) A missing summary or a missing URL has an **honest state** — a title without a link is information, not a door.
(4) The fixture must force a held-for-length story, because today's snapshot has none and the current test's premise is coupled
to mutable pagination.

**Rewritten ask.** A deterministic fixture holds a story for length; the close page draws it in the product reader; the door's
title and summary come from the source; it opens the intended destination or states it is unavailable; the item stays **held**
and is not counted as printed; and reopening the archived edition shows the same door.

**Ambition.** Goal beyond the goal: nothing the paper could not fit disappears without a way back — and the way back is a page a
reader can point at.

**Falsifiers.**

1. **A forced held case draws exactly one door** in the product reader (`/workbench/plan` → `Reader.svelte`), on A4 and phone,
   with no page over its box.
2. **Title and summary are source-derived**: the summary is a verbatim substring of the source's deck; a missing deck states so.
3. **It opens**: click and keyboard reach the intended destination, or the row states it is unavailable — a null URL is never
   rendered as a working link.
4. **The item stays held**: the plan's `held` record is unchanged and the item is not counted as printed.
5. **The archive reopens it**: after the setting that produced the edition is removed, the saved edition still shows the door.
6. **The test is not coupled to mutable pagination**: the fixture forces the hold, so a capacity change cannot remove the
   condition the test exists for.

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

1. Read `briefs.py`, `fromPlan.ts`'s region iteration, and the close page's plan shape.
2. Make the close page drawable with rows (the region-less page), then the door rows.
3. The forced-held fixture and the six falsifiers; A4 and phone.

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
