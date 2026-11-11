---
id: TASK-DK0174
title: "Preserve changed item content on ingest"
owner: "Dhruv Khatod"
branch: ""
base: "ae6e1bfa0d1ddc0f80af6fb87069a4d8a29a3de5"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-07"
updated: "2026-11-11"
---

## Goal

Preserve changes to item fields used by supported rendering and composition when ingestion decides whether to append a version. Keep append-only semantics, stable handling of unchanged items, and an explicit hash-version transition.

## Non-goals

Do not modify unfinished work or rewrite historical item versions. Do not add unrelated plugin fields or settings.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Audit field consumers and hash migration behavior, not only the event start repro.
- **Raw material:** Plugin payload schemas, ingestion and hash code, consumers, docs, existing tests, and the verified event-start hash collision.
- **Method and tools:** Trace each supported type's behavior and rendered facets; use test-first regression tests for ingestion and version transitions; draft ADR for the gated composition path.
- **Independent proof:** Focused tests fail before the fix and pass after it; repository verification gate and human ADR review.
- **Rewritten ask:** Ensure ingestion appends a new immutable version whenever supported rendered or composition-relevant content changes, without losing existing versions or repeatedly rewriting unchanged content.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Trace plugin item schemas, rendered consumers, existing version-hash tests and callers; identify stable fields and transition constraints.
2. Add failing tests, implement the smallest correct version-hash change, and draft a gated ADR.
3. Run focused tests and the appropriate verification gate; record limitations and evidence.

## Progress
- Owner approved auditing all supported rendered fields rather than fixing event start alone. Reproduced equal hashes for otherwise identical events with different starts_at.
- Owner approved ADR-0058 and its hash-version transition.

## Recall
### 2026-11-07T21:21:52+00:00 ingestion: INBOX, INBOX, INBOX, INBOX
### 2026-11-07T21:21:52+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/composition/versions.py`, `backend/app/services/ingest.py`
- `backend/tests/test_ingest_content_fields.py`, `backend/tests/test_pool_batch.py`
- Accepted `docs/adr/0058-hash-rendered-item-content.md` records the owner's decision.

## Claims
- kind: command_ran
  command: uv run pytest backend/tests/test_ingest_content_fields.py backend/tests/test_composition_versions.py backend/tests/test_pool_batch.py -q
  result: 36 passed, including PostgreSQL ingestion.
- kind: gate_passed
  command: make verify-fast
  result: pass; 1210 tests passed, 6 skipped, 487 deselected, svelte-check clean.
- kind: gate_passed
  command: make verify-full
  result: pass; 1225 fast tests, 492 slow tests, 1157 Vitest tests, and 468 Playwright tests passed. The target delegates Docker boot and OpenAPI drift to CI.
- kind: file_exists
  path: docs/adr/0058-hash-rendered-item-content.md

## Blockers
- none

## Terminal Status
- **Current state:** Owner approved ADR-0058; make verify-full passed.
- **Next action:** Commit the approved change.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
