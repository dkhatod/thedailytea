---
id: TASK-DK0181
title: "A proof of one section keeps its tail"
owner: "Dhruv Khatod"
branch: ""
base: "fe1f13ee9b394564cce280f2636e6bb229acf004"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-07"
updated: "2026-11-07"
---

## Goal

A proof asks what one section looks like at its allowance. Its excess does not
continue into the back of the paper: it is cut and counted, so the drawing stops
where the allowance stops.

Measured on the owner's paper (`fbacdab6`, `overflow: continue`, `latest` with no
length, prose allowance probed to 1 page):

```
plan(fullest=True, subject="latest")  pages=24  latest: allowance 1, used 3, placed 3, of 8
plan(fullest=True, subject=None)      pages=1   (nothing opened)
```

The mechanism is `walk.py:203` — items past an allowance are shed into a fragment
with `pages=None`, so the tail grows until the page ceiling. In a real compose
that is right (ADR-0047 §7). In a proof of one section it answers a question
about the paper with the shape of a tail.

## Goal detail

## Non-goals

- Not the subject scoping itself, which landed in TASK-DK0180: only the subject
  loses the window and the seen set, and only it sees sketch copies.
- Not the ceiling tolerance, which stays.

## Definition
- **Beyond the ask:** the note should say how many stories continue, so a reader
  who authored `continue` is told where their excess goes instead of seeing it
  vanish.
- **Raw material:** `walk.py` shed branch, `plan.py` `overflow` threading,
  `Walk` state and `fork()`.
- **Method and tools:** the walk carries the preview's subject (or an empty set)
  and does not shed that section's leftover: it cuts with `moved_for_space`, and
  the count reaches `fill`/the note.
- **Independent proof:** `plan(fullest=True, subject=<dynamic section>)` on a
  `continue` layout reports `page_count` equal to the allowances it used, and
  `items_available > items_placed` with the difference visible as cuts.
- **Rewritten ask:** "Show me this section at its allowance, and do not grow a
  tail past it."

## Plan
1. `Walk` gains `no_continue: frozenset[str]`, threaded from `plan(overflow=...)`.
2. The shed branch cuts instead of shedding for a section named there.
3. `plan` passes `{subject}` when a preview scopes to a section, empty on a
   compose.
4. Test: a `continue` layout with a dynamic subject and 8 items, 1-page probe,
   page count stays at the allowance and the cuts are counted.

## Progress
- 2026-11-08: found while verifying TASK-DK0180 on the owner's paper. The section
  proof no longer refused, but its tail still reached the ceiling.
- 2026-11-08: built. `Walk.no_continue` (a frozenset of section keys) reaches the
  walk from `Composed.plan(no_continue=...)`; the shed branch cuts instead of
  shedding for those sections. A scoped preview names its subject, so only the
  question's section stops at its allowance — a compose is untouched.
- 2026-11-08: measured on the owner's paper (`latest` open, prose allowance probed
  to 1 page): `pages` went 24 → 11 with `ceiling_cuts` 0, and the 10 extra sheets
  are the placed story's own continuation, not a tail. Allowance 2 gave 21 pages,
  allowance 1 gave 11 — the length tracks the story, not the ceiling. Today, a
  compose, stayed 1 page.

## Artifacts
- ADR-0047 §7 (overflow continue) needs a sentence: a proof of one section does
  not continue.

## Claims
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: criterion_met
  criterion: A proof of one section stops at its allowance instead of growing a
    tail past it.
  evidence: backend/tests/test_edition_preview_modes.py
    ::test_a_section_proof_cuts_its_tail_instead_of_continuing_it — the compose
    with `overflow: continue` places more and draws more pages; the proof cuts at
    the allowance with no ceiling loss.

## Blockers

## Terminal Status
- **Current state:** CODE_READY — the rule is built, tested, and measured.
- **Next action:** set READY_FOR_REVIEW.
- **PR:**
- **Merge commit:**


<One or two sentences. What does "done" mean? Be precise enough that the
final claim can be verified against it.>

## Non-goals

<What this task deliberately does NOT touch.>

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** <what a top professional in this field would do here that
  the requester is not asking for>
- **Raw material:** <the rawest sources to work from — spec sections, invariants,
  a failing repro, real data — not a digest or summary of them>
- **Method and tools:** <the specific methods and tools to use>
- **Independent proof:** <what, other than the agent or the requester, would
  show the result is right>
- **Rewritten ask:** <the request restated to ask for exactly the above>

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1.
2.
3.

## Progress
- <date>: <what happened, what was decided>

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>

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
