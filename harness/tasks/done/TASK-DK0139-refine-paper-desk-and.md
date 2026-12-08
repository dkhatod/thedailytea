---
id: TASK-DK0139
title: "Refine paper desk and clear Ruff"
owner: "Dhruv Khatod"
branch: ""
base: "566c4dff8c68b4677625ee604516b15aaf35108b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-06"
updated: "2026-11-06"
---

## Goal

Refine the standalone paper desk mockup with an understandable, characterful delivery schedule and scalable collapsible section controls; resolve the reported Ruff errors.

## Non-goals

Do not change the production paper settings or implement production-scale source search in the mockup.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Make schedule controls accessible and large-library designs honest about prototype limitations.
- **Raw material:** Existing paper desk study, real settings semantics, delivery illustration and Ruff diagnostics.
- **Method and tools:** Use a paperboy route-card motif, collapsible folio groups, search-first source and tag flows; fix Ruff in the existing untracked skill without changing behavior.
- **Independent proof:** Browser interaction and responsive checks, Ruff and full gate.
- **Rewritten ask:** Remove proof headings; clarify delivery, design a thematic schedule and scalable collapsible settings, and fix unrelated Ruff errors.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Diagnose Ruff and inspect the current mockup.
2. Revise the standalone study and fix the Ruff errors.
3. Test in a browser and run the full verification gate.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-06T08:35:43+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/mockups/settings/paper-desk-study.html`
- `.agents/skills/blank-page/scripts/find_refs.py`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: uv run ruff check .
  result: passed after formatting the pre-existing skill script and correcting its file handling; documented script-specific Ruff exceptions for CLI output, subprocesses and long help text.
- kind: command_ran
  command: isolated Chrome CDP interaction checks
  result: passed for collapsed folio, schedule day selection, tag search, and 390px and 1440px widths; console empty.
- kind: command_ran
  command: python3 -m py_compile .agents/skills/blank-page/scripts/find_refs.py
  result: passed; CLI help also ran.

## Blockers
- The disposable local test database was at migration 0002, missing `edition_items.page`. It was upgraded to 0015; the reproduced schema test passed. The next full gate exposed stale fixture users. The standard test sweep removed 155 fixture users; a reproduced cleanup failure now passes. The full gate has not been rerun after cleanup.

## Terminal Status
- **Current state:** Mockup and Ruff fixes complete; full gate blocked by backend test database schema errors.
- **Next action:** Rerun the full gate after the local disposable test database upgrade.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
