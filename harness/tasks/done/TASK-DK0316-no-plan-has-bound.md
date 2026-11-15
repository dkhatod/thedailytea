---
id: TASK-DK0316
title: "No plan has bound a measured round since Phase B"
owner: "Dhruv Khatod"
branch: ""
base: "a0d7474f02098c7d60acfe0bf0e2f0fc67529125"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "tooling"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A measured round binds a plan built since Phase B. The page-box comparison compares the **drawn** box, not a field the body
grid now owns.

## Non-goals

- Weakening the refusal. A genuinely stale DOM must still refuse, with both digests.
- Any change to the box's meaning; `columns` is a body-grid fact and stops being a box field.

## Definition

**Reading.** `build.py --measured <snapshot>` refuses on **every** plan built since `TASK-DK0298` Phase B:

```
geometry: the plan draws a4 in another box than today's
```

The differing field is `columns`: the plan's `geometry.columns` is the **edition's body-grid count** (2, set by `grid_of`),
while `A4.as_dict()` still says `1`. `build.py` compares every field of today's box against the plan's recorded geometry, so the
mismatch is permanent and **no measured round has bound since Phase B** — which is why page counts since then have been
estimate-pass numbers wearing a measured label, and why three shapes were reported as un-bindable for the wrong reason (it was
blamed on a CSS change to the page height, which was reverted).

**Assumptions.** (1) The page **box** is `{width, height, margins, content, font, line}`; how many columns the body runs is a
**grid** fact and belongs to `pages[].grid` / `body_grid`, which the plan already states. (2) The plan's recorded `geometry`
should either stop carrying `columns` or carry the box's own value — one author, not two. (3) The refusal's other checks
(digests, block ids, head words) stay exactly as they are.

**Ambition.** Goal beyond the goal: a field that describes the body never masquerades as a field that describes the page — the
same one-author rule that has now bitten this cycle six times in different clothes.

**Rewritten ask.** Make the geometry comparison compare the page box only: drop `columns` from what the box states (or hold it
at the box's own value and let `grid` own the count), keep `grid` as the body's authority, and prove a measured round binds
again on a fresh plan and a fresh DOM. Then report the page counts with the measured pass for all four snapshots.

**Falsifiers.**

1. `build.py --measured` **binds** on a fresh plan + fresh DOM for every snapshot the slice builds; the refusal is gone.
2. A genuinely stale DOM still **refuses**, with both digests — `TASK-DK0292` is not weakened.
3. `columns` has one author: the plan's `pages[].grid` / `body_grid`, not the box. Say which code changed to make that true.
4. The first measured page counts since Phase B are reported per snapshot and shape, with the pass.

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

1. Reproduce the refusal and name the exact field pair.
2. Give `columns` one author; make the box comparison compare the box.
3. Bind a round; report the measured counts and prove the stale case still refuses.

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
