---
id: TASK-DK0285
title: "A page that is cut is refilled, not left short"
owner: "Dhruv Khatod"
branch: ""
base: "e35218b29a54920feade045c94a2dd50b6861a7e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A boundary cut never manufactures air: the material that one sheet held is spread over the sheets the cut creates, and
each resulting page is filled from the material that follows it, so a cut does not turn one full page into three short
ones.

## Non-goals

- Changing the rule that one piece of material may not print under another piece's head (the cut stays).
- The banker (`TASK-DK0271`), which balances a page that is short of *material*, not of *reflow*.
- Reading order (`TASK-DK0284`) — a prerequisite in the same file, not this task.

## Definition

**Reading.** Measured, stage by stage, by `TASK-DK0281`. `paginate` (stage a) filled **one** sheet with blocks `[8, 6, 9]`
to **799.13 of 803.86** — full. `split_at_boundaries` (stage b) then cut that sheet into three pages, keeping the sheet's
reason on the first piece:

| page | blocks | used_px | free |
|---|---|---|---|
| p2 | `[8]` | 192.6 | 611.3 |
| p3 | `[6]` | 484.5 | 319.4 |
| p4 | `[9]` | 122.0 | 681.9 |
| **sum** | | **799.1** | **1612.4** |

The material is conserved (799.1 = the original 799.13) and the capacity is not: three sheets offer 2,411.58px for
799.1px of material. **The air the owner sees is this, not a missing banker** — p2+p4 cost 1,293.2px, and the closing run's
own story key costs another 927.3px (p10+p11). `image-heavy` A4 p7's 626.9px is the same cause alone.

**Assumptions.** (1) A cut is a correctness rule (one piece per page) and it stays. (2) After a cut, the paginator may
place further material on the new pages — the cut currently ends placement, which is why it creates air. (3) Filling must
respect the same rules: a piece never prints under another's head, a picture never overtakes text, and the identity stays
truthful.

**Ambition.** Goal beyond the goal: no transformation in the composer can increase the paper's page count without adding
material — the invariant that would have caught this in the first place.

**Rewritten ask.** After the cut, continue placement into the resulting pages in reading order until each is as full as
the rules allow; keep every existing reason and identity; and assert that a cut changes what a page holds without
changing the total page count except where material genuinely does not fit.

**Falsifiers.**

1. The `[8, 6, 9]` case: after the fix, the three pages are each as full as the rules permit, and the total page count for
   that material is `1 + ceil(overflow / capacity)`, not `3`.
2. `long-read` A4: total air on the cut pages falls from 1,612.4px to the material's own remainder; the pages that change
   are named with their before/after used_px.
3. No page breaks an existing rule: no page holds two pieces' material under one head, no picture overtakes text
   (`TASK-DK0284` asserted), and every page's identity names the piece it opens.
4. A page that is genuinely full before the cut stays full after it (p1, p6, p7, p8 unchanged).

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

1. Reproduce the `799.13 -> 192.6 + 484.5 + 122.0` cut from the paginator directly.
2. Continue placement after a cut, in reading order, under the existing rules.
3. Assert the four falsifiers; rebuild once, after DK0284 lands, and report both the numbers and the pass.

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
