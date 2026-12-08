---
id: TASK-DK0230
title: "A jump cue is a label, not an icon button"
owner: "Dhruv Khatod"
branch: ""
base: "ae2b54b7a18a05b261ba2fb931f46e5aebae3d62"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

The "Full story on page B1" cue prints as a label on the page, but on a real edition it is squeezed into
a 32 x 32 box, wraps to five lines and draws over the brief beside it. Done means: the cue occupies the width of
its own line, never overlaps a neighbour, and a browser test holds the geometry — on a real composed edition, not
a fixture.

## Non-goals

No change to the cue's wording, to which page it names, or to the follow behaviour when it is
clicked. No composer change: the rows it charges are correct; the drawing is what is wrong. No phone/spread fit
work (that is a separate observation from the same smoke).

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** I read this as a drawing defect, not a composer one: the cue is charged the
  rows it needs and the plan is right, but the element inherits an icon-button box (`display: grid`, 32 px
  square) from a broad rule, so its text wraps inside the box and overflows. Two readings existed: (a) fix the
  global button rule, (b) fix this button. I chose (b) — every other button that relies on the 32 px square is an
  icon, and widening the base rule would move them all.
- **Questions asked:** none needed. Found by the app smoke before the PR (a real edition, two AniList sources,
  1440 and 390); the owner asked for the smoke and for this to be recorded rather than fixed mid-PR.
- **Beyond the ask:** a professional would make the *class* of defect impossible: a label button and an icon
  button look identical in the markup (`<button class="…">`), so the next label inherits the icon box too. The
  durable fix is that the icon box is opt-in (`data-icon` or a class), and a test asserts no `.placed-sheet`
  button is both square and multi-word.
- **Raw material:** the live edition that showed it (paper `16ee8920-…`, edition 1: briefs rail from two AniList
  sources), `frontend/src/lib/reader/PlacedSheet.svelte` (the `{jump}` button and `[data-item].rail`), the computed
  geometry recorded in this task (button 32 x 32, `display: grid`, `white-space: normal`; parent grid-area spans 4
  of 12 columns), and `tests/reader.e2e.ts` for the reader's existing browser proofs.
- **Method and tools:** make the cue an inline label (auto width, no wrap), find the rule that gives it the icon
  box and make that box opt-in, then prove the geometry in the browser: the cue's box must be wider than its text
  and must not intersect any sibling's box.
- **Independent proof:** a Playwright assertion on a composed edition: every "Full story on page …" cue has
  `width > height * 2` and zero intersection with its siblings' rectangles; plus a mutation (restore the icon box)
  that fails it. This is a rectangle measurement, not a screenshot diff, so it cannot pass by luck.
- **Rewritten ask:** "Make the jump cue draw as the label it is: find the rule that boxes it as an icon, make that
  box opt-in, and prove in the browser that no cue overlaps a neighbour and none wraps into a square."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Reproduce on a composed edition and record the computed styles (already done: 32 x 32, `display: grid`).
2. Find the rule that sets the icon box; make it opt-in rather than inherited by every `.placed-sheet` button.
3. Give the cue its own line: auto width, `white-space: nowrap`, no shrink.
4. Browser test: for every jump cue, width > height * 2 and no sibling intersection; red-before by restoring the
   wide rule.
5. Note the phone spread observation separately (sheet drawn 142 px wide in a 390 px viewport) so it is not lost.


## Progress
- 2026-11-11: found during the pre-PR app smoke; recorded, not fixed, because the
  branch is gated and this defect predates it (the markup is identical on origin/main).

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
