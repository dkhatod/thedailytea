---
id: TASK-DK0287
title: "A hold is decided from the pages that print"
owner: "Dhruv Khatod"
branch: ""
base: "7c54593c35dd8cbd9c726e46439340cbae601eda"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A block is never both held and printed. A hold recorded against a page that no longer exists in the finished edition is
dropped, and the plan and the drawn pages agree about what the edition carries.

## Non-goals

- Whether the trailer joins a page (`TASK-DK0286`, which this unblocks).
- Deciding what a held block *means* for cross-edition accounting; the reason stays, only the stale record goes.
- Updating any test to accommodate a contradiction.

## Definition

**Reading.** Found while measuring `DK0286`'s join, on `long-read` phone. The build emits

```
segment.held {page: 17, blocks: [49], kinds: ['closing'], px: 64.0}
```

while the drawn plan prints block 49 on page 9 (`[41, 42, 46, 47, 48, 49]`). So one block is **excluded and printed at
once** — `body.excluded-and-printed`, the contradiction the disposition accounting exists to refuse (`AssertionError:
('phone', [49])`). The record also names **page 17**, which the joined edition no longer has: the hold was decided against
pre-join pagination and left standing.

**Assumptions.** (1) A hold is a decision about an edition's pages, so it must be taken from the pages that print, not
from pages a transformation removed. (2) The claim the accounting test makes is correct; the record is wrong, so the test
stays and the code changes. (3) `folding.py` is at 611/611 — if the fix does not fit, extract, do not raise.

**Ambition.** Goal beyond the goal: no transformation can leave a record pointing at a page that no longer exists — the
general form of "a record speaks only for the inputs it was taken under".

**Rewritten ask.** Decide the hold from the finished pages: a block a surviving page prints cannot also be held, and a
hold may not name a page the edition no longer contains. Assert on every snapshot and both shapes.

**Falsifiers.**

1. For every plan: `held ∩ printed == {}`, and every `segment.held` names a page number that exists in that plan.
2. `long-read` phone, the measured case: block 49 is printed, not held, and no record names page 17.
3. A synthetic case where a block is genuinely held (its page is dropped and nothing prints it): the hold stands, with its
   page and blocks correct.
4. The disposition accounting test passes **unchanged** — no assertion relaxed.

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

1. Reproduce the held-and-printed record on long-read phone from the build.
2. Move the hold decision onto the finished pages (folding, then the exclusion assembly in contract).
3. Assert the four falsifiers; then DK0286 can land on top with its own fold falsifier.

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
