---
id: TASK-DK0238
title: "An edition lifts one sentence once"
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

A sentence and a number may be lifted **once per edition**: no two pages may quote the same sentence, and no two pages may
 lift the same figure. Done means the edition records which quotations and figures it used, a second page that would reuse
 one is refused by name (`device.quote-already-used`, `device.figure-already-used`, naming the page that used it), and the
 banker's choice on that page falls to another device or to a short page with a reason.

## Non-goals

No change to how a single page chooses its device, no new device, no reader change. It does not dedupe pictures across
 pages (ADR-0075 already governs repeats within an item, and a repeated plate across pages is a separate question).

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner asked for this directly ("let's avoid duped quotes"). The defect is a
  *page-scoped* check standing in for an *edition-scoped* fact: the plan records repeats per page, and nothing looks across
  pages, so the same sentence can be the pull quote on page 2 and page 7 of one paper, which reads as a typesetting
  accident.
- **Questions asked:** the owner decided the rule ("avoid duped quotes"); the open sub-question — whether a figure may be
  lifted twice when the two clauses differ — is answered in this Plan rather than asked: **no**, one figure per edition,
  because the reader meets the number, not the clause.
- **Beyond the ask:** a professional would keep the used set **on the edition**, not derive it after the fact: the plan
  carries `devices_used: [{kind, code, item, block, page}]`, so a critic can print "page 7 wanted the sentence page 2
  already lifted" instead of the composer silently choosing something weaker.
- **Raw material:** `intent/devices.py` (the choosers), `intent/plan.py` (the device record and `repeats`),
  `intent/pagination.py` (where a page's devices are settled), `intent/ledger.py` (what is compared), and the two
  preference orders in `intent/quotation.py`.
- **Method and tools:** pass an edition-scoped `used` set down the page loop; have the choosers ask it before accepting a
  candidate; record refusals with the page that used it; then the banker (M3) sees the reduced candidate list.
- **Independent proof:** three falsifiers: (1) a day with one very quotable sentence used on page 2 cannot use it on page 7
  — page 7 records `device.quote-already-used` naming page 2 and chooses another device or ends short with a reason;
  (2) two different sentences still print on two pages, so the rule does not empty the paper; (3) the same figure in two
  items is refused only when it came from the same item (a number two stories independently state is two facts).
- **Rewritten ask:** "Make the lifted sentence and the lifted number edition-scoped: record what the paper used, refuse a
  second use by naming the page that used it, and prove the paper still fills when the best sentence is spent."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Read the device choosers and where a page's devices are settled; write the `used` shape in this task.
2. Thread an edition-scoped set through the page loop; the choosers consult it before accepting a candidate.
3. Record the refusal as a device reason naming the page and the block that used it.
4. Three tests as above, built on real material from the frozen fixtures (the long-read day has one obvious quotable
   sentence, which is the worst case for this rule).
5. Composition suite; then the banker's candidate list is smaller, which M3 must handle — say so in the report.


## Progress
- 2026-11-11: opened at the owner's request after the guardrail sweep named edition-level device reuse.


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
