---
id: TASK-PG0001
title: "Skip onboarding to create a default first paper"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "c2c008e56ac8cc336b16b9bd7d6fe2c9ae7e477f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "onboarding"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-14"
updated: "2026-10-14"
---

## Goal

A user who skips onboarding can confirm creation of a user-owned `front_page` paper with the six approved Substack starter sources and default weekday schedule, then wait for a first edition. The first edition is still generated and stored, but the reader UI is handled separately; after success, the user returns to `/home`.

## Non-goals

- Politics as a starter genre, claims of verified Substack popularity rankings, or a Substack-specific plugin.
- Shared paper/source rows across accounts.
- New settings systems separate from the existing application surfaces.
- Reserved `backend/app/features/` extension seam.
- The custom edition reader UI; another contributor is handling that frontend.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Add failing backend tests for starter catalog validity, onboarding creation, user scoping, idempotency, and partial source failure; add frontend route/action/reader tests for confirmation, progress, failure and completion states.
2. Implement versioned starter catalog and an authenticated onboarding service/endpoint that atomically creates the first paper, links six RSS sources, stores defaults, marks onboarding complete and queues compose work.
3. Implement SvelteKit onboarding confirmation/action and progress polling using existing job APIs; route new users through onboarding while preserving full-settings access.
4. Keep edition generation and data APIs available; defer the edition reader UI to the other frontend workstream.
5. Update onboarding/user-flow/API docs and generated OpenAPI artifacts as required; run targeted tests, then `make verify-fast` and relevant full verification.

## Progress
- 2026-10-14: Accepted ADR-0010 and began repository inspection. Onboarding page was a placeholder; backend onboarding/catalog was absent; existing job-status and edition APIs were present. Harness onboarding recall returned no rules; frontend recall recorded in this task. The `test-driven-development` and `superpowers:writing-plans` skills were unavailable in this environment.
- 2026-10-14: Implemented the catalog, authenticated onboarding API/service, idempotent first-paper job creation, onboarding confirmation/progress UI, edition reader/intro and unavailable-source display, and related documentation/OpenAPI updates. Added and updated backend/frontend tests. `make verify-fast`, `make verify-full`, frontend autofixer and harness seam check pass.
- 2026-10-14: Follow-up: traced apparently stuck onboarding to local setup omitting the required background worker. Added `make dev-worker` and corrected README setup. Replaced full-page progress refresh with SvelteKit polling and added stage-based progress feedback with a clear note that it is not a time estimate.
- 2026-10-14: Removed the custom edition reader frontend at the user's request while preserving backend edition generation and data APIs. Onboarding success and old edition URLs now redirect to `/home`; reader UI is out of scope for this task.
- 2026-10-14: Merged latest `origin/main` (full-text article fields). Resolved edition API response and regenerated OpenAPI/client to keep both `profile_id` and article fields. `make verify-full` passed (555 backend passed, 6 skipped; 18 frontend unit tests; 2 Playwright tests), `make docs-drift` passed, slow CI tests passed (157), npm audit found no vulnerabilities, and isolated Docker app stack returned `/readyz` status ok. Harness seam check passed.

## Recall
### 2026-10-14T19:43:31+00:00 frontend: none
### 2026-10-14T20:02:17+00:00 api: none
### 2026-10-14T20:02:18+00:00 sources: none
### 2026-10-14T20:02:18+00:00 testing: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0010-onboarding-default-first-paper.md` (accepted)
- `backend/app/onboarding/catalog.py`, `backend/app/services/onboarding.py`, `backend/app/api/v1/onboarding.py`
- `frontend/src/routes/onboarding/`; `frontend/src/routes/edition/` contains a redirect only
- `docs/onboarding.md`, `docs/user-flows.md`, `docs/ARCHITECTURE.md`, `README.md`, `Makefile`, `openapi.json`, `frontend/src/lib/api/generated/client.ts`
- `frontend/src/lib/onboarding-progress.ts` and `frontend/src/lib/onboarding-progress.test.ts`
- `harness/tasks/active/TASK-PG0001-skip-onboarding-to-create.md`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass (2026-10-14; original implementation)
- kind: command_ran
  command: frontend npm run check, npm run test:unit -- --run, Svelte autofixer, make -n dev-worker, git diff --check
  result: pass (22 unit tests; 0 Svelte diagnostics; autofixer clear)
- kind: command_ran
  command: make verify-full after merging origin/main
  result: pass (555 backend passed, 6 skipped; 18 frontend unit tests and 2 Playwright tests passed)
- kind: command_ran
  command: make docs-drift
  result: pass after merging origin/main
- kind: command_ran
  command: uv run pytest backend/tests harness/tests -q -m slow
  result: pass (157)
- kind: command_ran
  command: npm audit --audit-level=high
  result: pass (0 vulnerabilities)
- kind: command_ran
  command: isolated docker compose app boot and GET /readyz
  result: pass (database ready; migration head 000000000005)
- kind: command_ran
  command: frontend npm run check, npm run test, and Svelte autofixer for edited pages
  result: pass (0 diagnostics; 20 unit tests and 2 Playwright tests passed)
- kind: command_ran
  command: python3 harness/bin/harness.py check --task TASK-PG0001 --fail-on-seam
  result: pass (API seam recall recorded)
- kind: criterion_met
  criterion: Skip onboarding creates a user-owned first paper with six starter Substacks and queues first edition generation.
  evidence: backend/app/services/onboarding.py; backend/tests/test_onboarding_db.py and test_onboarding_catalog.py; make verify-full
- kind: criterion_met
  criterion: User can follow job progress, retains successful backend edition generation, and returns to /home when composition finishes.
  evidence: frontend/src/routes/onboarding/+page.server.ts; backend/app/services/onboarding.py; backend/tests/test_edition_api.py; frontend/src/routes/edition/[editionId]/+page.server.ts; frontend npm run check and npm test

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW
- **Next action:** Review and push the merged ISSUE#9 branch.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
