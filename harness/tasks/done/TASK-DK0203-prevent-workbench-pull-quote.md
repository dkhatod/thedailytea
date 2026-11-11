---
id: TASK-DK0203
title: "Prevent workbench pull quote clipping"
owner: "Dhruv Khatod"
branch: ""
base: "b095e65dc1cc3bc6e99b437958ef677f5a590130"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition_workbench"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-11"
---

## Goal

Keep the first character of experimental workbench pull quotes inside the quote box.

## Non-goals

Do not redesign quotes or change production composition.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner confirmed the negative indent is the issue. This is a routine CSS correction.
- **Questions asked:** The owner confirmed the suspected negative indent as the cause.
- **Beyond the ask:** Preserve layout measurement and prevent regressions.
- **Raw material:** Experimental renderer CSS, quote measurer, and rendered page tests.
- **Method and tools:** Add a regression test and remove the indent using existing tools.
- **Independent proof:** A regression test and the relevant workbench test suite.
- **Rewritten ask:** Keep pull quote text inside its box without altering other quote styling.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect quote measurement and tests.
2. Add regression coverage and remove the negative indent.
3. Run tests and record verification.

## Progress
- 2026-11-09: Replaced the negative pull quote indent with zero. The regression failed before the change and passed after it.

## Recall
### 2026-11-09T00:04:36+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- scripts/composition_workbench/experimental/draw.py
- scripts/composition_workbench/tests/test_experimental_plans.py

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: uv run pytest scripts/composition_workbench/tests -q
  result: 199 passed, 3 skipped
- kind: criterion_met
  criterion: Pull quotes do not use a negative indent.
  evidence: test_pull_quotes_do_not_indent_text_outside_the_box

## Blockers
- none

## Terminal Status
- **Current state:** Ready for review; `make verify-fast` passed via the harness fast gate. Workbench tests: 199 passed, 3 skipped.
- **Next action:** Owner checks the quote visually; the supplied temporary screenshot was inaccessible.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
