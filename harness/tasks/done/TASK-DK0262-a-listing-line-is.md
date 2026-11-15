---
id: TASK-DK0262
title: "A listing line is charged what it prints"
owner: "Dhruv Khatod"
branch: ""
base: "92e5b6f48c0d37c3f0504aaaddc0fe963279df4c"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

`docs/page-contract.md` §3 promises that **Line**, **Row** and **Tile** text is clipped with `…` to the number of
 lines they are charged. Each measures `min(bound, lines)` and clips nothing, so a long headline can be charged two rows
 and print five — the pointer defect three times, one level up. Done means one `clip_to(lines, bound)` helper called
 where each charge is computed, three tests that assert **both** the charge and the printed line count, and no look
 charging more than it prints.

## Non-goals

No new look, no change to a bound's value, no reader redesign. It does not touch `contents`/pointer (DK0263 owns that
 unit) or the composer's row arithmetic beyond the clip.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** A charge and a drawing that disagree is class 2 (unbound claim) and class 1 (two
  authors): the bound is written in the measure and the text is printed by the walk, with nothing comparing them. The
  decision the reviewer of that family asked for is taken here: **a listing line clips; it is not charged its full
  height** — a headline needing five lines is a brief or a story, not a listing line.
- **Questions asked:** the agent that found it asked whether to fix all three; answered yes in Q102 §1, with the clip
  decision above. `DK0263` takes the pointer/contents unit separately because it changes a look's unit, not a clip.
- **Beyond the ask:** a professional would make the disagreement **impossible** rather than fixed: one helper called from
  the charge, so the printed bound and the charged bound are the same expression. A test that compares two independent
  constants can pass while a third copy drifts.
- **Raw material:** `docs/page-contract.md` §3, `look_measure.py` (`line_entry_px`, `row_entry_px`, `tile_caption_px`,
  `contents_entry_px`), `walk_entries.py`, `PlacedSheet.svelte`'s note that the drawer trusts the charge, and the pointer
  fix in `58c5f69` as the model.
- **Independent proof:** three tests, each asserting the charge **and** the printed text for the same item (a 40-char
  headline at a rail's width is the fixture the pointer case used); a fourth that a short headline is unchanged; and a
  mutation that removes the clip fails all three.
- **Rewritten ask:** "Make every look print what it charges: one clip helper, called where the charge is computed, with
  a test per look that asserts the rows charged and the lines printed are the same number."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Read §3 of the page contract and the four `*_entry_px` functions; write the bound each promises.
2. Add `clip_to(lines, bound)` and call it where each charge is computed — never in the walk as a second place.
3. Three tests: charge and print agree for Line, Row, Tile; a short headline is untouched.
4. Mutation: remove the clip, assert all three fail.
5. Composition suite; report whether any real fixture was printing more than it charged.
## Progress
- 2026-11-11: opened from the pointer fix (`58c5f69`), which proved the class on `contents`.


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
