---
id: TASK-DK0137
title: "Design editor desk paper settings mockup"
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

Create a standalone, distinctive editor's desk mockup for paper settings, centered on content decisions and a paper proof.

## Non-goals

Do not change the production workspace, backend, or saved settings.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Show a coherent editing workflow and responsive, accessible interaction states, without generic dashboard styling.
- **Raw material:** Existing paper settings controls and docs/composition.md; owner-approved editor's desk direction.
- **Method and tools:** Standalone HTML mockup with focused header, section outline, paper proof, contextual tools, and safe draft actions.
- **Independent proof:** Inspect the mockup in a browser at desktop and mobile sizes and test key interactions.
- **Rewritten ask:** Design a fresh paper settings mockup with Home replacing the main navbar; prioritize what the paper prints, keep layout tuning secondary, and leave production untouched.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect existing mockup conventions and recall frontend lessons.
2. Build an isolated interactive editor's desk mockup.
3. Check browser states, record evidence, and run the applicable gate.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-06T08:13:11+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/mockups/settings/paper-desk-study.html`

## Claims
- kind: file_exists
  path: docs/mockups/settings/paper-desk-study.html
- kind: command_ran
  command: isolated headless Chrome CDP interaction and viewport checks
  result: section selection, dirty state, discard and disclosure passed; no horizontal overflow at 390px or 1440px; browser console empty
- kind: criterion_met
  criterion: Standalone illustrative editor's desk with a Home link, section outline, proof, content controls and draft actions.
  evidence: docs/mockups/settings/paper-desk-study.html
- kind: command_ran
  command: uv run harness/bin/harness.py task update TASK-DK0137 --status READY_FOR_REVIEW --full
  result: failed in verify-fast Ruff on 130 errors including the pre-existing untracked blank-page skill script.

## Blockers
- `make verify-full` stops in Ruff on 130 errors, including pre-existing untracked `.agents/skills/blank-page/scripts/find_refs.py`. Unrelated files were left untouched.

## Terminal Status
- **Current state:** Mockup built and browser interaction checks passed; full gate blocked by unrelated Ruff errors.
- **Next action:** Review the mockup with the owner; rerun the full gate after the unrelated errors are resolved.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
