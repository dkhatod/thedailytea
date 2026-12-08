---
id: TASK-DK0240
title: "A story the page cap cut must say so"
owner: "Dhruv Khatod"
branch: ""
base: "e4c30dcc53f28ff0fea05798a9723d3ac24ea507"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A story the page cap cut must **say so on the page**. Done means every placement whose text is not all printed carries a
 note that names the reason and where the rest is, `ledger.omission-unstated` has its counterexample, and a page that
 prints a story's head with no note fails the ledger rather than looking complete.

## Non-goals

No change to the page cap, no change to truncation rules, no reader redesign. It does not stop a story being cut — it
 makes a cut impossible to make silently.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner picked "spent but silent" from the sweep. The rule exists (`ledger.omission-unstated`,
  and the page note "the rest of this story is in your reader"), but the ledger code has **no counterexample** that proves
  it fires — so a page can print a head and stop, and nothing fails.
- **Questions asked:** none needed; the sweep named it and the owner approved. The open question — whether the note is a
  device (charged rows) or furniture (free) — is answered here: **furniture**, because a note that costs rows makes the
  composer prefer silence.
- **Beyond the ask:** a professional would make the note's presence a **ledger symmetry**: for every placement whose
  printed text is shorter than the source's, one note; for every note, a source that was actually cut. Two directions, one
  test each, so a stray note (a lie) and a silent cut (an omission) both fail.
- **Raw material:** `intent/plan.py` (the page note and the placement foot), `intent/pagination.py` (where the cap cuts),
  `intent/ledger.py` (`omission-unstated`), `intent/segments.py` (what counts as printed), the reader's
  `PlacedSheet.svelte` ("The rest of this story is in your reader"), and `vocabulary_growth.py` for the row.
- **Independent proof:** three checks: (1) a cut placement with no note fails `ledger.omission-unstated` (the missing
  counterexample); (2) a note on a placement that was **not** cut fails a new `ledger.note-without-cut`, so the note is
  not decoration; (3) a page where a story is cut and the note prints passes both, on real material from the long-read
  fixture.
- **Rewritten ask:** "Make a cut story say so: one note per cut placement, one cut per note, and the ledger proves both
  directions on real material."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Find where the cap cuts a placement and where the note is written today; write down both sides.
2. Make the note furniture (no rows charged) and require it whenever a placement's printed text is shorter than its
   source's.
3. Add the missing counterexample for `ledger.omission-unstated`, plus the reverse finding `ledger.note-without-cut`.
4. Three tests as above on the long-read fixture; register the reverse code as a row.
5. Composition suite; report whether any real fixture page was printing a silent cut.


## Progress
- 2026-11-11: opened from the guardrail sweep (spent but silent), at the owner's direction.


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
