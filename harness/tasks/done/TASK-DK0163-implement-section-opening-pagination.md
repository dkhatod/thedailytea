---
id: TASK-DK0163
title: "Implement section opening pagination"
owner: "Dhruv Khatod"
branch: ""
base: "9537cae0bfeb5806812bb7547074e8b598fbdc90"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-07"
updated: "2026-11-07"
---

## Goal

Make each non-empty section start on a fresh page, finish started stories inside their section, and report a resource-limit failure rather than silently cutting a section or story when the page ceiling prevents this.

## Non-goals

Sparse-page sharing (a follow-up), a replacement numeric resource ceiling, pixel-perfect opening slots, Spotify, and changes to historical editions.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Avoid silent content loss, preserve immutable historical editions and explain failures across actual compose and preview paths; distinguish started-story continuations from unstarted overflow.
- **Raw material:** TASK-DK0161, composition walk and plan callers, page contracts, relevant ADRs, compose and preview error handling, and representative layout fixtures.
- **Method and tools:** Record recalls; inspect seams and callers; write failing behavior tests before changes; draft required ADR and use existing structured failure mechanisms. Ask the owner if implementation uncovers unresolved behavior.
- **Independent proof:** Layout and consuming-surface tests for fresh openings, quiet sections, long stories, ceiling failures, both overflow policies, and historical edition compatibility; appropriate final verification gate.
- **Rewritten ask:** Start non-empty sections on fresh pages first; add sparse sharing later after review. Finish a started story within its section, even beyond its page target. If the internal page ceiling prevents the result, stop and explain rather than return an incomplete edition.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 100

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect existing pagination, limit behavior, user-facing failure paths, and seam approvals; write an independently testable implementation plan.
2. Add red tests for fresh starts, continuations and safe limit failures; implement the smallest cohesive change and draft the required ADR.
3. Verify all affected layers, document evidence and follow-up work, and run the required final gate.

## Progress
- Owner chose fresh section pages first, with sparse sharing designed later; a ceiling failure must stop and explain; started stories finish within their section.
- Added `test_each_nonempty_section_starts_on_a_fresh_page`; it fails on the current composer because both non-empty sections start on A1.
- The current worker collapses compose exceptions to `compose_failed`, and the job service permits only a small set of error codes. A useful limit explanation must be carried through compose, worker/job status, preview, and their consuming surfaces; changing the solver alone would not satisfy the approved failure behavior.
- Owner reviewed and accepted ADR-0051 for the pagination and cross-layer error contract.
- Owner chose to show scheduled page-limit failures on Sources until a newer edition succeeds, while preserving access to the previous edition.
- Owner approved keeping quiet-section notices and media-grid headers on paper and counting their printed rows in the page furniture check; ADR-0051 records the contract amendment. The intermittent B1 failure was caused by the media header, not a quiet notice.
- Owner asked to continue after the initial budget; extended the tool-call budget to cover cross-layer integration and verification.

## Recall
### 2026-11-07T02:16:19+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-07T02:16:19+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-07T02:16:19+00:00 editions: none
### 2026-11-07T02:35:29+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-07T03:01:17+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/tests/test_layout_pages.py` — regression tests for fresh openings, quiet sections, continuations and ceiling failures.
- `docs/adr/0051-section-openings-and-page-limit-failures.md` — accepted contract.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: uv run pytest backend/tests/test_edition_api.py backend/tests/test_edition_preview.py backend/tests/test_edition_preview_modes.py backend/tests/test_compose_service.py backend/tests/test_layout_pages.py backend/tests/test_layout_split.py backend/tests/test_composition_layout.py backend/tests/test_page_contract.py backend/tests/test_worker_observability.py -q --tb=short
  result: 179 passed before final documentation and regression additions
- kind: command_ran
  command: cd frontend && npx vitest run
  result: 117 files and 1136 tests passed before final small changes
- kind: gate_passed
  gate: full
  command: uv run harness/bin/harness.py task update TASK-DK0163 --status READY_FOR_REVIEW --full
  result: make verify-full passed on the final code revision
- kind: criterion_met
  criterion: Page-limit failures do not persist a partial edition or mark its items seen, and their code reaches preview and job status.
  evidence: backend/tests/test_compose_service.py, backend/tests/test_edition_preview.py, backend/tests/test_worker_observability.py and backend/tests/test_edition_api.py.

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW; full verification passed.
- **Next action:** Owner reviews ADR-0051 and the implementation; sparse sharing and placement-aware retry remain separate follow-ups.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-full
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
