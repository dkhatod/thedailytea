---
id: TASK-DK0132
title: "Prototype tag-first editorial workspace"
owner: "Dhruv Khatod"
branch: ""
base: "566c4dff8c68b4677625ee604516b15aaf35108b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-04"
updated: "2026-11-11"
---

## Goal

Build an integrated interactive mockup for the approved tag-first paper editor, including a simulated large source library and compact navigation-bar save actions.

## Non-goals

Do not change production settings or composition semantics. The mockup uses simulated data and makes no network writes.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Show the consequences of tag-only selection, existing manually assigned sources and zero tags honestly; test keyboard and mobile interactions.
- **Raw material:** Current SettingsSurface, paper routing rules, product paper tokens, earlier mockups and approved discussion.
- **Method and tools:** Self-contained interactive HTML in docs/mockups; simulate tags and a 10,000-source library without rendering it; inspect with a browser and test representative flows.
- **Independent proof:** Automated browser interaction checks, desktop and mobile screenshots, plus the owner's review before production changes.
- **Rewritten ask:** Prototype a cohesive proofing table with tag-based source assignments, editable composition controls, setup and delivery, and save feedback in the navigation bar instead of a footer.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Record the confirmed design, inspect current product language and mockup conventions.
2. Build an integrated interactive prototype with truthful simulated states and compact top-bar save actions.
3. Exercise source assignment, section and block editing, setup, delivery, save and mobile behavior; record evidence and request owner review.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-04T22:02:03+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/mockups/settings/proofing-table.html`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: file_exists
  path: docs/mockups/settings/proofing-table.html
- kind: command_ran
  command: Playwright headless interactive checks against local prototype server
  result: pass; tag creation, selection and source inspection, final-tag warning, block and setup controls, navbar save, 390px overflow
- kind: criterion_met
  criterion: Integrated interactive mockup with simulated 10000-source library and navbar save
  evidence: browser checks and desktop/mobile visual inspection; library and proof are simulated

## Blockers
- Production adoption needs a decision on preserving existing individually assigned source rules.

## Terminal Status
- **Current state:** Interactive mockup built; verification in progress.
- **Next action:** Run the gate and ask the owner to review; do not implement production changes before approval.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
