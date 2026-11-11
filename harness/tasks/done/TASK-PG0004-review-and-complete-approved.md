---
id: TASK-PG0004
title: "Review and complete approved account profile implementation"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "0c9e1db90260fb629a45150664548fa59bbf43c6"
status: DONE
subproject: "frontend"
depends_on: []
created: "2026-10-26"
updated: "2026-10-31"
---

## Goal
Review and complete the user-approved account backend and profile frontend, with focused security/correctness fixes, persistent avatars, deployment documentation and browser tests.

## Non-goals
No archive/home changes, paper switcher, reserved extension seams, commits or branches. Preserve all pre-existing user work.

## Definition
- **Beyond the ask:** Verify private response behavior on failures as well as success, and exercise actual browser image conversion instead of trusting server-render tests.
- **Raw material:** backend/app/{api/v1,services,repositories}/account.py; backend/tests/test_account*.py; frontend/src/routes/profile/**; existing archive/home browser mocks; compose.yaml; docs/auth-and-api.md; docs/testing-and-deployment.md; docs/ARCHITECTURE.md; harness/harness.toml.
- **Method and tools:** Trace authentication, scoped SQL, transactions, Argon2 thread offload, Origin forwarding, PNG bounds and Svelte enhancement; focused pytest/Vitest/Playwright, Svelte autofixer, then make verify-full and the harness review gate if possible.
- **Independent proof:** Regression tests must observe offloaded hash work, rejected foreign origins, private cache headers, real converted upload bytes and persisted configuration. Full verification determines review readiness; record blockers honestly.
- **Rewritten ask:** Complete the already-approved account/profile implementation using existing Python/Svelte patterns; fix concrete issues only in account/profile and explicitly authorized deployment/docs/test files, document gated API decisions, test conversion and account interactions, and record terminal status without commits.

## Approved scope and implementation
User explicitly confirms implementation approval in the request. Keep current UI and API shape; username/timezone, password change retaining current session, private local PNG avatar and logout only. API remains internal; browser uses SvelteKit. No new reserved seam implementation.

## Progress
- 2026-10-26: Read architecture, command contract and trigger config. Existing account SQL is user-scoped; timezone schedule propagation is already implemented. Found synchronous Argon2 in async account service. Standalone `uv run harness` is unavailable; use `uv run python harness/bin/harness.py`.

## Recall
### 2026-10-26T22:22:56+00:00 api: none
### 2026-10-26T22:22:56+00:00 schema: none
### 2026-10-26T22:22:56+00:00 auth: INBOX
### 2026-10-26T22:22:56+00:00 frontend: RULE-009, INBOX, INBOX, INBOX, INBOX

## Artifacts
- docs/adr/0026-private-account-profile.md (proposed; no reserved seams touched)
- compose.yaml (avatar-data volume, AVATARS_DIR, BODY_SIZE_LIMIT=3M)
- frontend/src/routes/profile/profile.e2e.ts (four integration cases)
- frontend/tests/fake-api.mjs and frontend/playwright.config.ts (per-session account mock and selectable port)
- backend/tests/test_account.py (Argon2 thread regression)
- docs/auth-and-api.md; docs/testing-and-deployment.md
- backend/app/api/v1/account.py
- backend/app/services/account.py
- backend/app/repositories/account.py
- frontend/src/routes/profile/
- openapi.json and frontend/src/lib/api/generated/client.ts (regenerated account endpoint contract)

## Claims
- Final integration: `make docs-openapi` regenerated the OpenAPI document and TypeScript client; `npm run check` passed with zero errors/warnings, and `git diff --check` passed.
- kind: command_ran
  command: uv run pytest backend/tests/test_account.py backend/tests/test_account_db.py -q
  result: pass (22 tests, including PostgreSQL account integration)
- kind: command_ran
  command: FAKE_API_PORT=4181 make verify-full
  result: pass (fast gates, full backend/harness tests, Vitest and both complete 206-case Chromium Playwright runs)
- kind: command_ran
  command: docker compose --profile app config --quiet
  result: pass
- kind: command_ran
  command: npx @sveltejs/mcp svelte-autofixer ./src/routes/profile/+page.svelte
  result: pass (no issues or suggestions)
- kind: criterion_met
  criterion: Focused security/correctness review without archive/home edits
  evidence: Thread-offload regression; profile Origin/cache regressions; four profile Chromium browser cases; persistent volume and multipart headroom in compose.yaml; docs/auth-and-api.md and docs/testing-and-deployment.md; draft docs/adr/0026-private-account-profile.md.

## Blockers
- No implementation/test blockers. ADR-0026 is proposed for human review.
- Docker configuration validated; image build/boot and independent OpenAPI drift are CI-owned and were not performed by make verify-full (the Makefile explicitly reports this).
- Browser evidence is Chromium only. Firefox requires a manual check in this environment; WebKit was not run.

## Terminal Status
- **Current state:** READY_FOR_REVIEW. Harness gate reran make verify-fast and passed after the successful make verify-full.
- **Next action:** Human review of account/profile implementation and proposed ADR; manual Firefox check.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:** None.
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
