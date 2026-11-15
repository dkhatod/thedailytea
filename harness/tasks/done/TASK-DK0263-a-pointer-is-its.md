---
id: TASK-DK0263
title: "A pointer is its own page unit, as the ADR says"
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

Accepted **ADR-0053** says a `contents` block measures each entry with `contents_entry_px` and prints "two headline
 lines at most", while `looks.py` resolves `contents` to the **`line`** unit — so `entry_rows("contents", …)`,
 `contents_entry_px` and the walk's `contents` branch are unreachable from the composer. Done means `contents` gets its
 own page unit (`pointer`), `POINTER_MAX_LINES` is the only bound, `LINE_MAX_LINES` stops being a second constant that
 must agree with it, and a test proves a contents entry charges and prints the pointer's bound.

## Non-goals

No change to what a contents block lists or to its pointers' targets. It does not change the composer's rule for any
 other look, and it does not touch the `line` bound itself.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Two readings — the catalogue is right and the ADR is stale, or the ADR is the contract
  and the catalogue entry is stale. The ADR is accepted and cites `contents_entry_px` by name, and a page contract states
  a unit's bound; a look's `unit` field is a *pointer at* that contract. So the ADR wins and `looks.py` is corrected.
- **Questions asked:** the agent asked which is stale; answered in Q102 §2. Its interim choice — keying the clip on the
  authored look and bounding by `min(POINTER_MAX_LINES, LINE_MAX_LINES)` — was the right reversible move and is replaced
  by this task, so the ambiguity stops being bounded and starts being gone.
- **Beyond the ask:** a professional would make the unit's bound **live next to the unit**, so a look says `unit:
  "pointer"` and the contract's own constant is found from there. Two constants that must agree is class 7; one constant
  found from one place is the fix.
- **Raw material:** `docs/adr/0053` and `docs/page-contract.md` §3, `looks.py` (`LOOKS["contents"].unit`, `LOOKS["line"]`),
  `look_measure.py` (`contents_entry_px`, `LINE_MAX_LINES`, `POINTER_MAX_LINES`), `walk_entries.py`, and the pointer fix in
  `58c5f69`.
- **Independent proof:** a contents block with a 40-character entry charges and prints the pointer's bound (one test); a
  regular `line` block is unchanged (second); and `grep` shows one constant where there were two, with no second bounded
  copy anywhere in `looks.py` or `look_measure.py`.
- **Rewritten ask:** "Give `contents` its own page unit as ADR-0053 says, make that unit's bound the only one, and remove
  the second constant that exists to keep up with it."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Read ADR-0053, §3 of the page contract, `LOOKS["contents"]` and `LOOKS["line"]`; write the two units' bounds down.
2. Give `contents` unit `pointer`; find the bound from the unit rather than from a look-specific constant.
3. Delete `LINE_MAX_LINES` if `line`'s bound is otherwise stated, or the duplicate, whichever the contract names once.
4. Two tests as above; `grep` proof of one constant.
5. Composition suite; report whether a real `contents` fixture was printing unbounded.
## Progress
- 2026-11-11: opened from `58c5f69`, which found the catalogue resolving `contents` to `line` while ADR-0053 names a
  pointer unit.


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
