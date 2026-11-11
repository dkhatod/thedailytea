---
id: TASK-DK0141
title: "Draft paginated settings search ADR"
owner: "Dhruv Khatod"
branch: ""
base: "566c4dff8c68b4677625ee604516b15aaf35108b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-06"
updated: "2026-11-11"
---

## Goal

Draft a reviewable ADR for scoped, bounded source and tag search in paper settings.

## Non-goals

Do not implement or accept the proposed contract.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Address tenant isolation, stale searches, draft retention, truthful coverage and measured large-library behavior.
- **Raw material:** Existing paper source endpoint, repository, settings loader and selection semantics, ADR template and repo seam rules.
- **Method and tools:** Review the existing flow and document a narrow additive contract and alternatives.
- **Independent proof:** Docs verification and human review of the proposed ADR.
- **Rewritten ask:** Propose the cross-layer contract required before scalable settings search can be implemented.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect the current source and settings flow.
2. Draft the proposed contract and alternatives.
3. Verify documentation and hand off for human review.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-06T08:46:19+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0049-paginated-paper-settings-search.md`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: gate_passed
  command: make verify-docs
  result: passed via `uv run harness/bin/harness.py task update TASK-DK0141 --status READY_FOR_REVIEW --docs-only`.
- kind: file_exists
  path: docs/adr/0049-paginated-paper-settings-search.md
- kind: criterion_met
  criterion: A proposed ADR defines the search boundary and its review requirements.
  evidence: docs/adr/0049-paginated-paper-settings-search.md

## Blockers
- none

## Terminal Status
- **Current state:** ADR drafted as proposed, not accepted.
- **Next action:** Human review; implementation remains blocked until acceptance.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-docs
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
