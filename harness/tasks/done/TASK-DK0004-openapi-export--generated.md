---
id: TASK-DK0004
title: "OpenAPI export + generated TS client + CI drift check"
owner: "Dhruv Khatod"
branch: "fix/openapi-client"
base: "aa02c969422cb52b15823e3173de4509b0a274ed"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "foundation"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-13"
updated: "2026-10-13"
---

## Goal

`make docs-openapi` works end to end: `openapi.json` regenerates from the
FastAPI app without a database, the TS client regenerates from the spec, and
CI fails on drift (`make docs-drift`), so the generated client cannot silently
diverge from the API (docs/auth-and-api.md §10).

## Non-goals

- The missing `scripts/validate_catalog.py` / `validate_layouts.py`
  (`docs-validate` stays broken until those land; `docs-drift` is independent).
- Upgrading/downgrading typescript: openapi-typescript@7.13.0 peer-requires
  TS ^5.x, the project uses TS 6, so it runs via pinned `npx`, not as a dep.
- Frontend code consuming the client (reader UI is #18).

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `backend/app/export_openapi.py`: build the app with a dead DB URL, write
   `openapi.json`.
2. Generate `frontend/src/lib/api/generated/client.ts` via pinned
   `npx openapi-typescript@7.13.0` (peer-dep conflict with TS 6 blocks a real
   dependency).
3. `make docs-drift` = regenerate + `git diff --exit-code`; wire it into the
   CI backend job. `docs-drift` no longer depends on `docs-validate`
  (scripts don't exist).

## Progress
- 2026-10-13: Implemented. `openapi.json` + generated client committed from
  main (auth routes; the editions routes land with TASK-DK0003 and will
  regenerate on merge). `make docs-drift` passes locally; CI step added to
  the backend job of `.github/workflows/verify.yml`.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/export_openapi.py`, `openapi.json`,
  `frontend/src/lib/api/generated/client.ts`, Makefile + CI drift step.

## Claims
- kind: command_ran
  command: make docs-drift
  result: pass (2026-10-13; regenerate + git diff --exit-code clean)
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: openapi.json
- kind: file_exists
  path: frontend/src/lib/api/generated/client.ts
- kind: criterion_met
  criterion: CI fails on OpenAPI/client drift
  evidence: `.github/workflows/verify.yml` backend job step "OpenAPI/client drift"

## Blockers
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
