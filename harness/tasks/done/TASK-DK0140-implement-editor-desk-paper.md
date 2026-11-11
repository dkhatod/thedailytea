---
id: TASK-DK0140
title: "Implement editor desk paper settings"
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

Implement the approved editor desk paper settings design, preserving production behavior and supporting genuinely scalable, user-scoped source and tag search.

## Non-goals

Do not change paper composition semantics or discard advanced controls.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Preserve keyboard, mobile, no-JavaScript fallback, dirty-state recovery and previews; prove tenant isolation and bounded queries.
- **Raw material:** Approved paper desk mockup, existing settings surface and callers, source and tag APIs, data model and seam rules.
- **Method and tools:** TDD for paginated server search and UI behavior; split responsibilities where needed; use Svelte tooling and browser checks.
- **Independent proof:** Automated backend and frontend tests, browser checks at multiple sizes and full verification.
- **Rewritten ask:** Ship the approved editor desk with functional existing controls and genuinely scalable search for large libraries.
- **Owner decision:** Include full backend-supported scale, not frontend-only filtering. The owner accepted ADR-0049 for implementation.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect callers, data flow, seam rules and test database before choosing implementation boundaries.
2. Implement user-scoped bounded search and the approved desk with tests.
3. Run focused tests, browser checks and full verification.

## Progress
- 2026-11-06: Owner accepted ADR-0049. Implemented the production desk, bounded source and tag search, batched alias lookup, and full-draft coverage. Kept the live preview, advanced controls and plain-form path. Added same-origin SvelteKit search routes and regenerated OpenAPI and TypeScript types.
- 2026-11-06: A local 10,000-source test exposed a ~4.8 s bad join plan; a scoped ID-first lookup reduced the page read to ~16–19 ms. Coverage and tag discovery stream rows so they use the composer's Unicode casefold semantics; coverage took ~76 ms. Results are local measurements, not production SLOs.
- 2026-11-06: Owner reinforced that this is a strong revamp. The desk now has an outline rail, central live paper, expandable folio and paperboy delivery route. Phone uses a horizontal outline followed by paper and folio.
- 2026-11-06: The second gate passed backend checks but stopped on two frontend design-token tests. The illustration now uses the existing paper tokens and the palette test covers the new folio. All 1,122 Vitest cases passed after the fix. A separate full Playwright run passed 431/432; updated the remaining test for the new folio and fixed the fake API's stale tag projection, then its focused rerun passed.

## Recall
### 2026-11-06T08:42:44+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-06T08:44:26+00:00 sources: none
### 2026-11-06T08:44:26+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-06T08:44:27+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0049-paginated-paper-settings-search.md` (accepted)
- `backend/app/repositories/paper_settings_search.py`, `backend/app/services/paper_settings_search.py`
- `frontend/src/lib/settings/SettingsSurface.svelte`, `SourcePicker.svelte`, and same-origin settings search routes

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: uv run pytest backend/tests/test_paper_settings_search_db.py -q --tb=short
  result: 6 passed, including 10,000-source measurement, Unicode casefold, cursor validation, full-draft coverage and cross-user 404.
- kind: command_ran
  command: uv run ruff check backend/app/repositories/paper_settings_search.py backend/app/services/paper_settings_search.py backend/app/api/v1/sources.py backend/tests/test_paper_settings_search_db.py
  result: passed.
- kind: command_ran
  command: uv run pyrefly check . --project-excludes 'harness-local/**' --project-excludes 'frontend/scripts/**'
  result: 0 errors.
- kind: command_ran
  command: uv run lint-imports
  result: 5 contracts kept.
- kind: command_ran
  command: cd frontend && npx vitest run
  result: 115 files and 1,122 tests passed.
- kind: command_ran
  command: cd frontend && TDT_WORKERS=3 npm run test:e2e -- --reporter=line
  result: 431 passed and one failed; corrected its folio locator and the fake API's tag projection, then the focused case passed. Full gate will retest.
- kind: command_ran
  command: make docs-openapi
  result: Regenerated artifacts; SHA-256 checks confirmed no drift.
- kind: gate_passed
  command: TDT_WORKERS=3 uv run harness/bin/harness.py task update TASK-DK0140 --status READY_FOR_REVIEW --full
  result: Passed make verify-full on the final code revision.

## Blockers
- None for review. The first gate found a stale disposable-test user and a date-sensitive event fixture; both were resolved. The second found two design-token assertions; both were resolved. The third full gate passed.

## Terminal Status
- **Current state:** Ready for owner review; the full gate passed.
- **Next action:** Owner reviews the production design.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
