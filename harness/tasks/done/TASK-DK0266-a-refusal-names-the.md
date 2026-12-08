---
id: TASK-DK0266
title: "A refusal names the candidate it refused"
owner: "Dhruv Khatod"
branch: ""
base: "a23a9c6f42750a3e0febc8a97fb46e228130578a"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

`look.unmet` tells the truth about the decision it refuses. Done means three things: (1) the reason names **the
candidate the capability check refused**, with that candidate's own `missing`/`has`, beside `requested` and the role's
`adjusted_from`; (2) a **block-level** refusal says the block refused and names the item that caused it, so a placement
never claims a lack belonging to its neighbour; (3) `LOOKS["tile"].needs` includes `title`, as ADR-0078 §1 states and a
caption implies.

## Non-goals

No change to which look a page prints, beyond the `tile` requirement's own consequence. No new reason code
(`look.unmet` stays), no suitability work (`DK0250`), no drawing path.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** A reviewer reproduced `{look: "tile", missing: ["body"], has: ["art","title"]}` for a
  block whose lead role had changed the candidate to `story` — the subject and the evidence described different
  candidates — and `{missing: ["art"], has: ["title"]}` on an item that *has* art, because a block-level intersection was
  reported as each placement's fact. Both are class 1 (two authors) and class 2 (unbound claim): the record speaks for a
  decision it was not taken under.
- **Questions asked:** the reviewer asked for either the implementation or the ADR to move; Q106 decided per case. Here
  the implementation moves, because the ADR's three-way record is what a reader and a critic need.
- **Beyond the ask:** a professional would make the refusal **self-describing**: `requested`, `adjusted_from`, `look`,
  `missing`, `has`, and `subject` (item or block+item) are enough for a reviewer to re-derive the decision without
  reading the code. That is the same standard as `{kind, code, params}` everywhere else.
- **Raw material:** `looks.py` (`resolve_look`, `Resolution`, `LOOKS["tile"]`), `capability.py` (`unmet`, `look_fields`),
  `arrange.resolve_block` (the block runs), `walk_state.presented` (the frozen record), the register row for `look.unmet`,
  and the reviewer's two reproductions with their exact JSON.
- **Independent proof:** three falsifiers, red-before: (1) an explicit `tile` block with one artful and one artless video
  on a page whose role pins `story` → the refusal's `look` is `story`, `requested` is `tile`, `adjusted_from` is `tile`,
  and `missing` is `["body"]`; (2) a media block where only the artless item caused the refusal → the artful placement's
  reason has `subject: {kind: "block", …, item: <artless>}`, never `missing: ["art"]` about itself; (3) a `tile` request on
  an item with art and no title is refused naming `title`.
- **Rewritten ask:** "Make the refusal describe the decision it refused: name the candidate, keep the reader's request and
  the role's adjustment beside it, say when the subject is the block and which item caused it, and let `tile` require the
  title it prints."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Reproduce both reviewer cases through `solve()` and paste the current JSON here.
2. Carry the refused candidate through `Resolution` (not `adjusted_from`) and record `requested`/`adjusted_from` beside it.
3. Give the block-level case a `subject` naming the block and the causing item; the placement's reason stops claiming it.
4. Add `title` to `LOOKS["tile"].needs`; run the suite and report what the stricter requirement demotes.
5. Three falsifiers (Q106 §1-2); the register row for `look.unmet` keeps its witness.

## Progress
- 2026-11-11: opened from the ADR-0078 review (Q106). The refusal named a look the page never tried, and a
  block-level lack was reported as each item's own. This task was briefly contaminated by a manager script that
  left another task's tail below its head; the body was split back on 2026-11-11 and `TASK-DK0265` restored.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- (none yet)

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other. -->

| claim | probe | result | not proved |
|---|---|---|---|
|  |  |  |  |

## Blockers
- none

## Terminal Status
- **Current state:** NOT_STARTED.
- **Next action:** implement the three-way refusal record and the `tile` title requirement.
- **PR:**
- **Merge commit:**

## Verification

``` bash
uv run pytest backend/tests/test_composition_look_capability.py -q
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
