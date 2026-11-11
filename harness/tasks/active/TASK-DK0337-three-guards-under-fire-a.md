---
id: TASK-DK0337
title: "three guards under-fire: a device lost to 0.7px, a bar below one page, a fold with no record"
owner: "Dhruv Khatod"
branch: ""
base: "a372688a4a87b8c2b521fafd3a74fbe160780ab9"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Three rules that exist on paper and cannot fire — or fire at the wrong threshold — on the paper. Each is named by a test that
refused to be re-derived, and each is a real defect rather than a stale expectation.

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** The pin re-derivation refused four tests as **composition** findings. Three are guards; the fourth (the
`publisher_label` string) belongs to `DK0327`. The three:

1. **`balance_move` ×2 — a device withheld for 0.7px.** The pull quote on page 2 is withheld with
   `device.withheld-for-space {room: 0.7, needed: 40}`, and the balance move that empties the page **does not retry it**. So a
   page is emptied to rebalance and the device that could fill it stays out over **seven tenths of a pixel**. Identical before
   the capacity change, so it is old, not new.
2. **`page_roles` — the bar is below one page.** *(Corrected by the agent working it: `FEATURE_BLOCKS` is **16** —
   `MIN_PAGE_BLOCKS × 2` with `MIN_PAGE_BLOCKS = 8` — not 40, which was a misreading in this task's first draft.)* A measured
   sweep puts the required bar in **[22, 30]**: at 21, page 1's own 21 blocks earn the feature and the test goes red; at 40 or 42,
   two reds. So the bar is **this profile's page capacity in blocks, computed** — a literal cannot satisfy the test it must keep,
   whichever literal is chosen. The rule still never fires today, for the reason in the sentence above: the threshold is under
   the quantity it compares against. (2026-11-11, `a0ed49f5`.)
3. **`page_head` — a fold with no record.** A page that is **9% full** emits **no fold record at all**, before and after the
   capacity change. Either the fold is not happening (and a 9%-full page should fold) or it happens without a record, which
   makes the fold unaccountable.

**Assumptions.** (1) A device withheld by a sub-pixel margin is a threshold bug, not a decision: the threshold should be a
**line** (or a device's minimum), never a float that rounds to zero. (2) A threshold that compares against a page's capacity must
be **recomputed from the page** — `FEATURE_BLOCKS` as a constant is the defect, not its value. (3) A fold that moves a page
**must** leave a record; a fold that cannot happen must say why (a share too large, a rule that refuses), and 9% is below any
sane floor.

**Rewritten ask.** Fix each at its threshold, prove each fires **and** that its legitimate neighbour still does not, and keep the
three tests that found them.

**Falsifiers.**

1. **The device**: a page with a pull quote that fits after the balance move **places it**; a page where it genuinely cannot fit
   withholds it with a reason whose `room` is a **meaningful** number (≥ one line), never 0.7.
2. **The feature bar**: the rule fires on a page that carries more blocks than a page can hold at the plan's own capacity, and
   the threshold is **computed** (a page's block capacity), not a literal; a mutation that restores `40` makes it unable to fire
   and turns the test red.
3. **The fold**: a 9%-full page that continues the story **folds with a record** naming the pages and the share, or records why it
   cannot; a page that legitimately does not fold records nothing and the test says which case it is.
4. All three original tests pass **without their assertions being relaxed** — the numbers change, the claims do not.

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

1. Read `pagination.py`'s balance move, `pages.FEATURE_BLOCKS`, and the fold's record path before changing either.
2. Fix each threshold at its source; a constant that compares against a page becomes a computed capacity.
3. The four falsifiers; the three original tests kept as they were written.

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
