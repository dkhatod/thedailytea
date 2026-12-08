---
id: TASK-DK0254
title: "A page's entry cap must be held where the page contract lives"
owner: "Dhruv Khatod"
branch: ""
base: "92348f3e9f887b93e6bd916fbc29506065bc4caf"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A block whose items narrow to `line` can now print more entries than a page contract allows
(`ENTRY_MAX_PER_PAGE = 24`), because a `line` costs two rows and a bodyless block no longer takes a story's space.
Done means the cap is enforced where the page contract lives, a block that would exceed it **spills** to the next page
with a `page.*` reason naming the block and the count, and no item is dropped to fit.

## Non-goals

No change to what a `line` costs, no change to the cap's value, no reader work. It does not enforce the cap
inside the walk (that is the wrong home — the walk does not own the page's contract).

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The capability agent found this while fixing the per-item rule and did not touch it,
  correctly: it is a page-contract decision, not a consequence of eligibility. Two readings: (a) the cap is advisory, (b)
  it is a contract. `page_check` treats it as a contract elsewhere, so (b).
- **Questions asked:** none needed; the agent's "would have asked" is the brief. The sub-question answered here: a block
  that spills **keeps its block identity** on both pages, so a reader sees one block continuing rather than two blocks
  invented to fit.
- **Beyond the ask:** a professional would make the spill **visible to the ledger**: the plan records `page.spilled` with
  the block, the count printed and the count carried, so a report can say *"the briefs block printed 24 on A1 and 6 on A2"*
  rather than a reader wondering why a list stops.
- **Raw material:** `page_check.py` (where the cap is defined), `page_bounds.py`, `walk.py`, `walk_state.py`,
  `intent/pagination.py`, `backend/tests/test_composition_pagination.py` (the page contract's own tests), and
  `backend/tests/test_dk0164_no_fit_probe.py` (the fixture that first showed entries exceeding a page).
- **Independent proof:** three falsifiers: (1) a block of 30 bodyless items prints 24 + 6 with `page.spilled` naming
  both; (2) no item is lost — printed + carried equals the block's items; (3) a block of 24 or fewer records no spill, so
  the field is not noise.
- **Rewritten ask:** "Hold the entry cap where the page contract lives: a block that would exceed it spills to the next
  page with a named reason and keeps its identity, and every item is accounted for."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Reproduce: a block of 30 bodyless items through the walk; record what the page prints today and what the contract says.
2. Enforce the cap at the page contract; the block spills with `page.spilled {block, printed, carried}`.
3. Keep the block identity across the spill; the ledger accounts for every item.
4. Three tests as above; then the page-contract suite.
5. No budget change beyond what the fix needs — ask me if a file must grow.


## Progress
- 2026-11-11: opened from a capability agent's "would have asked". A `line` block of 30 items
  can exceed `ENTRY_MAX_PER_PAGE` now that items narrow individually.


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

- **Tightened by the reviewer (Q101).** The test must assert that **every item is printed on a subsequent page or
  explicitly accounted for** (held with a reason), not merely that no page exceeds the count. "No page over 24" is
  satisfiable by dropping items, which is the defect this task exists to prevent.

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
