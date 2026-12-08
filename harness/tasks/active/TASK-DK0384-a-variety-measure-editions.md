---
id: TASK-DK0384
title: "a variety measure: editions differ from day to day"
owner: "Dhruv Khatod"
branch: ""
base: "071cbf8ffab81d2a1b858438bd7b57839e57e525"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-16"
updated: "2026-11-16"
---

## Goal

Show, in numbers, how alike our papers are. `app.curated.critic.variety` states a
signature per page plan and a distance between two signatures (0 same, 1 fully apart) using
only the contracts. A dev command prints the corpus matrix and what repeats. A test pins
today's numbers as a baseline so a change that makes the papers samier shows up.

## Non-goals

No change to the composer, the style or the editorial plan. No new setting. No target
number for variety: the pins are a baseline, not a goal.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** "Cover shape" reads as three facts of page 1: the lead
  kind (the role its lead block prints a headline with), whether a picture is drawn, and
  the block ids it carries; "lead kind" cannot mean the item's source kind because a page
  plan names no kind. A block id is a group id with its per-item index or uuid dropped, so
  two days' `body:3` compare equal. The distance is the unweighted mean of five parts in
  `[0, 1]`, because no owner has said one matters more.
- **Questions asked:** none needed. I recorded the formula and the corpus scope in
  `harness-local/inbox/oaknova.md` and took the most reversible option: no weights, and
  private days skipped silently when the corpus is absent.
- **Beyond the ask:** The printout ranks the five distance parts by mean distance, so the
  report names which part repeats rather than resting on one number. The corpus loader is
  shared by the printout and the test, so the pinned baseline and the table cannot drift.
- **Raw material:** `backend/app/curated/contracts/page_plan.py` (the only input),
  design §2 ("recurring formats", "a different edition daily", anti-goal "every page is
  expressive in the same way"), the eight fixture editions and six private days.
- **Method and tools:** red-first pytest, `ruff`, `pyrefly`, `lint-imports` (the critic may
  import only contracts), `check_sizes`, memguard 3000 MB.
- **Independent proof:** the composer composes the corpus; the test recomputes the
  signature from the composed `PagePlan` and compares it to a hand-read baseline table.
  A second, independent reading of the same plans is the review station's page counts.
- **Rewritten ask:** Measure how alike the corpus's editions are, from page plans alone,
  and pin today's numbers so a change toward sameness is visible.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The owner and the varied-covers lane read the printout; the
  test suite reads the pins. The measure must move when the pages change shape and stay
  put when only text changes.
- **Plausible failure:** A signature that reads composer-internal detail (a uuid, a block
  index) would differ between two identical papers; an over-weighted part would hide the
  cover's sameness behind page count.
- **Falsifier:** Two editions with the same pages must measure `0.0`; a plan and the same
  plan with one page renamed must move exactly the structure part; the test pins each
  composed edition's full page-label arc, so a silent re-shape fails.

## Plan
1. State the signature and the five-part distance in `app.curated/critic/variety.py`,
   from the contracts only.
2. Compose fixture and private editions once in `app/curated/dev/variety.py` and print
   the matrix, the repeats and the consecutive-day distances.
3. Pin the corpus numbers in `backend/tests/test_curated_variety.py` as a baseline; name
   the three biggest sources of sameness in the handoff.

## Progress
- 2026-11-16: measured the corpus (14 editions, mean consecutive-day distance 0.593;
  9 of 14 covers share one shape). Signatures, distance, printout and 11 tests are in
  place; the pins match the tree at this revision.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-16T22:17:42+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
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
