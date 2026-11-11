---
id: TASK-DK0214
title: "Build the recipe box catalog UI"
owner: "Dhruv Khatod"
branch: ""
base: "3706eda98f21472a1e140a73a6bba58cc6f2eec5"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-11"
---

## Goal

Give a reader a recipe box: list saved web recipes, write or edit one on a
structured card, see the exact JSON the API receives, preview what the selectors
read without saving, install one as a source, and remove it. Done means the whole
loop works in the real reader with no
JavaScript-only dead ends, another reader's recipes are still invisible, and the
recipe catalog is reachable from both the primary navigation and the add-source
flow.

## Non-goals

- No recipe sharing, public catalog, marketplace, or import by URL.
- No new scraper, selector language, or plugin code path.
- No persistent preview history; the dry run is one request and nothing is stored.
- Install still uses the existing verify-on-add path.
- No change to the production composer or ingestion normalizer.

## Definition

- **Assumptions and readings:** I read "recipe catalog UI" as the reader-facing
  half of ADR-0069: the API already saves, lists, installs and deletes; a reader
  still needs to see and edit recipes. I saw two placements: a top-level library
  and a panel inside Add a source. I chose both, because the library is where a
  reader manages recipes and Add a source is where a reader looks when adding a
  source. The `web_recipe` card now points at the box, with manual setup kept as
  a secondary path.
- **Questions asked:** The owner chose the recipe catalog UI from four directions
  after the composer was assigned to another agent, and asked for ambitious
  frontend design, the blank-page method, and animation judgement. No further
  question was needed before building; the placement question is recorded below.
- **Beyond the ask:** A top design engineer would make the catalog feel like the
  object it represents, not a generic settings table: a paper recipe card with a
  file tab, ruled ingredient rows, a stamp for the saved state, and a quiet index
  drawer. They would also add the missing PATCH verb so editing does not mean
  delete-and-recreate, add an in-card dry run so a non-power user can see the
  first stories before saving, keep the structured form usable without
  JavaScript, keep JSON as an escape hatch, and prove the states with screenshots
  and real DB tests.
- **Raw material:** ADR-0069, `backend/app/plugins/recipe.py`,
  `backend/app/api/v1/recipes.py`, existing sources/setup cards,
  `frontend/AGENTS.md`, `.agents/skills/blank-page/SKILL.md`,
  `.agents/skills/front-end-design/SKILL.md`, and
  `.agents/skills/find-animation-opportunities/SKILL.md`.
- **Method and tools:** Svelte 5 runes, SvelteKit form actions and progressive
  enhancement, a shared `recipe.ts` validator, a scoped PATCH endpoint, Playwright
  screenshots at desktop and mobile widths, Vitest, svelte-check, DB/API tests,
  and the repository gate.
- **Independent proof:** `npm run check`, the recipe validator tests, the recipe
  DB and preview-service tests, desktop/mobile screenshots of empty, new, saved,
  previewed and installed states, real save-edit-delete and preview Playwright
  flows, and `make verify-fast`.
- **Rewritten ask:** Build the recipe box UI on the existing scoped recipe API:
  list, create, edit, preview, install and delete; make it intuitive from both
  navigation and Add a source; make it feel like a real recipe card; keep
  keyboard, touch, reduced-motion and no-JS paths; and prove it with tests and
  screenshots.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Add `PATCH /v1/recipes/{id}` with scoped name/recipe updates, conflict and
   cross-user tests, and regenerated OpenAPI/client.
2. Build `/recipes`: server load, save/install/delete actions, a structured
   ingredient card, a JSON escape hatch, validation, empty/error/saved states.
3. Add a rate-limited `POST /v1/recipes/preview` that uses the same guard, scrape
   and render path, and draw the first three stories in the card with a
   found-field map. No save, no tab switch.
4. Place entry points in the mastbar, the Sources header, and the Web recipe
   card in Add a source.
5. Verify with svelte-check, Vitest, recipe DB/service tests, Playwright flows and
   screenshots, then run the gate and record evidence.

## Progress
- 2026-11-09: Chose the recipe box metaphor (paper card, file tab, stamp) and
  added the missing PATCH verb. Built the page and editor, then tested save,
  rename, JSON save, install and delete against the local app.
- 2026-11-09: Added the in-card dry run. It reads the first three stories through
  the same guarded scrape path, shows a field-found map and clipping preview,
  and is rate-limited per user. Tested with Hacker News on desktop and mobile,
  including the no-item state.
- 2026-11-09: Owner chose Sources-only placement. Removed the fifth primary-nav
  item; the recipe box stays in the Sources header and the Web recipe card in
  Add a source.

## Recall
### 2026-11-09T20:52:31+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-09T20:52:31+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-09T20:52:31+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-09T20:52:31+00:00 sources: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-09T20:52:31+00:00 ingestion: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/routes/recipes/+page.svelte`, `+page.server.ts`
- `frontend/src/lib/recipes/RecipeEditor.svelte`, `recipe.ts`, tests
- `backend/app/api/v1/recipes.py`, `backend/app/services/recipe_preview.py`
- `backend/app/repositories/recipes.py`, `backend/app/services/recipes.py`
- `backend/tests/test_recipe_preview.py`, `backend/tests/test_recipes_api_db.py`
- `docs/auth-and-api.md`, `openapi.json`, generated client

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: gate_passed
  command: make verify-fast
  result: pass — 1255 passed, 6 skipped; workbench 341 passed, 3 skipped; svelte-check clean
- kind: gate_passed
  command: make verify-docs
  result: pass — seam gate, scrub, 109 harness tests
- kind: gate_passed
  command: make docs-drift
  result: pass — OpenAPI and generated client clean
- kind: command_ran
  command: uv run pytest backend/tests/test_recipe_preview.py backend/tests/test_recipes_api_db.py -q
  result: pass — 13 passed
- kind: command_ran
  command: npm run check
  result: pass — 0 errors, 0 warnings
- kind: command_ran
  command: npm run test:unit -- --run
  result: pass — 1206 passed
- kind: command_ran
  command: npm run test:e2e:smoke
  result: pass — 10 passed
- kind: criterion_met
  criterion: A reader can list, create, edit, preview, install and delete a saved recipe without leaving the page.
  evidence: Playwright flows against the dev app: save, rename, JSON save, install, delete, validation recovery; preview read three Hacker News stories on desktop and mobile; empty/no-item/error states captured.
- kind: command_ran
  command: make verify-full
  result: blocked — 2 slow tests unrelated to this diff fail on the base: test_job_queue partial-index plan and test_pool_batch event-time append. The gate stops before Vitest/Playwright, which were run separately and pass.

## Blockers
- `make verify-full` is blocked on the two pre-existing slow tests above; neither touches recipes, preview or the frontend path.

## Terminal Status
- **Current state:** Code complete and ready for review. Fast, docs and smoke gates pass; full gate blocked on unrelated slow tests.
- **Next action:** Review the recipe box on desktop and mobile, and rerun `make verify-full` after the two slow tests are repaired.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
make verify-docs
make docs-drift
uv run pytest backend/tests/test_recipe_preview.py backend/tests/test_recipes_api_db.py -q
cd frontend && npm run check && npm run test:unit -- --run && npm run test:e2e:smoke
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
