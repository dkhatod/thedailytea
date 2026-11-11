---
id: TASK-DK0264
title: "A test asserts about its own rows, not a table's total"
owner: "Dhruv Khatod"
branch: ""
base: "42b5ae87c325b0b7ce7429de447fae652eb3fb75"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "testing"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A test asserts about **its own rows**, never about a table's total. Done means the row-count assertions in
`test_edition_preview.py` and `test_scheduler_db.py` (three named cases) are scoped to the rows the test created, or run
under a marker that owns the database, and the full suite can be run while another agent composes without going red.

## Non-goals

No change to what the tests prove; no weakening of an assertion — a scoped count proves the same
behaviour and also proves it on a busy database. No product code, no new fixture infrastructure.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Two agents composing at once made `assert {'editions': 62018} != {'editions': 62010}`
  fail, and `profile_item_seen: 43789 != 43788` — counts of a whole table, from a test that only writes a few rows. That is
  class 1 (two authors: the test and every other writer) applied to the database. It is also the reason the manager cannot
  certify the branch with `make verify-full` while agents work.
- **Questions asked:** none — an agent reported it as a finding in two consecutive reports, with the numbers.
- **Beyond the ask:** a professional would make the isolation **visible in the test's name or marker** rather than in a
  comment, so a reader knows whether a green means "nobody else was writing" or "the assertion scopes its own rows". A
  suite should not need a quiet room to be honest.
- **Raw material:** `backend/tests/test_edition_preview.py::test_a_preview_writes_nothing` and
  `::test_preview_page_limit_is_a_specific_problem_and_writes_nothing`, `backend/tests/test_scheduler_db.py::test_on_time_paper_ingests_early_and_composes_at_the_slot`,
  the fixtures in `tests/support.py` (`make_user`, the profile a test owns), and the two agents' reports with the numbers.
- **Independent proof:** the three named tests pass **while a second process composes** (run them with a background
  compose, or with a second worktree's suite running); and each still fails if the behaviour it guards is removed (a
  mutation each), so scoping did not weaken it.
- **Rewritten ask:** "Scope the row-count assertions to the test's own rows so the full suite is honest on a shared
  database, and prove it by running them while another composition is in flight."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Read the three tests; identify what each count is actually asserting about (an edition created, a preview that
   wrote nothing, a scheduler's run).
2. Scope each to rows the test owns (user, profile, or an id captured before the act); keep the assertion as strong.
3. Mutation each: break the behaviour, assert the scoped test still fails.
4. Run the three while a second compose runs (a background `make workbench` or a second worktree's selection); report.
5. Note in each test's name or marker which kind of isolation it relies on.
## Progress
- 2026-11-11: opened because two agents composing at once turned three tests red, and that makes
  `make verify-full` unusable precisely when a parallel stretch ends.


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
