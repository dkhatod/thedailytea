---
id: TASK-DK0098
title: "Let the reader edit the layout"
owner: "Dhruv Khatod"
branch: ""
base: "2e91b710af4d737d344cea49e1fb4c0db19b0b3f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0096"]        # routing by tag must work before a chooser offers it
created: "2026-11-01"
updated: "2026-11-01"
---

## Goal

Give the composer one validated save path, and the reader the first controls
over their paper. Today every paper gets the `front_page` preset and no one can
change it: there is no layout `PUT`, no validator and no editor.

Done, slice 1:

- **Sections:** add from a preset, rename, reorder, set the page budget, remove.
- **Sources per section:** choose sources and item kinds by name, never by tag
  syntax.
- **Blocks:** reorder, set `max`, keep or drop `allow_archive`.
- **Reset** to the preset.
- **Validation on save:** unknown keys refused; closed sets enforced; only the
  last section may be dynamic; `EDITION_PAGES_MAX` holds.
- A change applies to the next edition. A printed edition keeps its frozen
  layout.

Design: `docs/composer-extensibility.md` §3 (E2), §9; ADR-0038.

## Non-goals

- No look or width control: TASK-DK0094.
- No raw JSON editor (export and import stay their own design,
  `docs/layout-and-rendering.md` §10).
- No drag-and-drop, no free positioning and no live preview.
- No new setting beyond what §9 of the design lists.
- No change to how the composer reads a layout.

## Definition

- **Beyond the ask:** the reader must be able to get back. Every edit is
  reachable from the paper's settings, and "Reset to the preset" is visible,
  not buried. Validation names the field that is wrong, in one sentence with no
  code. The save path is the only writer, so no later control can invent a
  second one. The browser talks only to SvelteKit (hard invariant).
- **Raw material:** `docs/composer-extensibility.md` §3, §9; ADR-0038;
  `backend/app/core/papers.py` `DEFAULT_LAYOUT`, `layout_preset`;
  `backend/app/repositories/profiles.py` (the layout column and its read);
  `frontend/src/routes/papers/[slug]/settings/`;
  `docs/auth-and-api.md` (user scoping, 404 for another user's paper);
  `docs/layout-and-rendering.md` §3 (unknown keys).
- **Method and tools:** test-driven. One validator function in the backend,
  called by the `PUT` and by a test that walks a bad layout. SvelteKit `+page`
  actions for the write; the FastAPI route is internal. Use the generated TS
  client (OpenAPI drift is `auto`). Svelte 5 with the svelte MCP docs.
- **Independent proof:** `make verify-full` (Vitest, Playwright, OpenAPI drift,
  Docker boot). A backend test per validation rule; a scoping test that another
  user's paper returns 404; a Playwright path that adds a section, names a
  source, saves, and composes an edition that shows the new section.
- **Rewritten ask:** "Add the first structured layout editor and its single
  validated, user-scoped save path, with section, source, block and reset
  controls, and prove it with a composed edition."

## Budget
- max_attempts: 3
- max_duration: 8h
- max_tool_calls: 100

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

1. `harness recall --domain layout --domain api --domain frontend
   --for TASK-DK0098`.
2. Backend: one `validate_layout()` with a test per rule (unknown key,
   dynamic-not-last, pages > 24, bad enum value, empty section list).
3. Backend: `PUT /profiles/{id}/layout` — internal, `user_id` scoped, 404 for
   another user's paper. Test the 404.
4. OpenAPI export and the TS client, then the SvelteKit action that calls it.
5. Settings UI: section list (add/rename/reorder/pages/remove), source chooser
   (sources and kinds by name), block list (reorder, `max`), Reset.
6. Playwright: add a section, name a source, save, compose, see it print.
7. ADR-0038 status and the doc triggers. Gate: `--status READY_FOR_REVIEW
   --full`.

## Progress
- 2026-11-01: task created from `docs/composer-extensibility.md` §3 (E2) and
  §9.
- 2026-11-01: **backend slice done.** `services/layouts.py` holds
  `validate_layout` (one function, every fault collected as `{field, code}`)
  and the `get_layout`/`set_layout` path; `ProfileRepository.update_layout` is
  the single writer. `GET`/`PUT /v1/profiles/{id}/layout` are internal,
  scoped by `user_id` (404, never 403). `composition.pipeline._window_delta`
  is now public `window_delta`, so the validator and the composer cannot
  disagree about a window. 40 validator tests + 7 endpoint tests pass;
  `make verify-fast` green. OpenAPI and the TS client regenerated.
- Next: SvelteKit action and the settings editor (steps 4–5), then Playwright
  (step 6).

## Recall
### 2026-11-01T16:38:01+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0098` appends one `### ` line per domain. -->

## Artifacts
- `backend/app/services/layouts.py` — `validate_layout`, `set_layout`,
  `get_layout`, `InvalidLayoutError`.
- `backend/app/api/v1/layouts.py` — `GET`/`PUT /v1/profiles/{id}/layout`.
- `backend/app/repositories/profiles.py` — `update_layout`.
- `backend/tests/test_layout_service.py`, `backend/tests/test_layout_api_db.py`.
- `openapi.json`, `frontend/src/lib/api/generated/client.ts` — regenerated.
- ADR-0038 (drafted, merged with the code)

## Claims
<!-- Fill at READY_FOR_REVIEW. Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- none yet

## Blockers
- none

## Terminal Status
- **Current state:** not started
- **Next action:** step 1 of the Plan
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-full
```
