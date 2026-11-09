---
id: TASK-DK0213
title: "Add a scoped recipe catalog and source install API"
owner: "Dhruv Khatod"
branch: ""
base: "e327f72add349bb6de72b1d3b8b69e1dc4a55ff1"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

Give a reader a scoped recipe catalog and one install path: save a validated web recipe, list it, delete it, and create a `web_recipe` source from it. The recipe is data, the source is the existing plugin source, and every read and write is scoped to the owner.

Done means a user can install a recipe through the API without code, another user cannot see or use it, and the generated OpenAPI client stays in sync.

## Non-goals

- No sandbox and no user-uploaded Python.
- No recipe sharing, public catalog, or import from a remote URL.
- No frontend settings UI in this slice.
- No new scraper or selector behavior.

## Definition

- **Assumptions and readings:** I read "continue" as: build the API half of the recipe model we agreed on. The catalog stores data, not code; installing a recipe creates a normal `web_recipe` source through the existing `add_configured` path.
- **Questions asked:** The owner already chose recipes for users, code for operators, host-owned Scrapling, and the ADR + recipe prototype + fixes slice. This is the next additive slice in ADR-0069.
- **Beyond the ask:** A top professional would make the recipe row the unit of identity and authorization, reuse the existing source service instead of a second install path, validate the recipe before the row is written, and prove cross-user isolation at the API surface.
- **Raw material:** ADR-0069, `backend/app/plugins/recipe.py`, `backend/app/services/sources.py` `add_configured`, the source API patterns, the migration graph, and the OpenAPI generator.
- **Method and tools:** One `recipes` table keyed by `user_id`, a repository with scoped queries, a service that validates through `recipe_from_config`, three recipe routes and one install route, generated OpenAPI, and DB/API tests.
- **Independent proof:** A DB test that saves, lists and deletes a recipe; a cross-user test that gets 404; an install test that creates a `web_recipe` source and carries the saved config; `make verify-fast` and `make docs-drift`.
- **Rewritten ask:** Add a user-scoped recipe catalog and install API. Validate recipes before storage, reuse the existing configured-source path for installation, keep every query scoped, generate the client, and prove isolation and installation.

## Plan
1. Add the `recipes` migration, model projection, repository, and data-model note.
2. Add recipe service and API: list, create, delete, install as a `web_recipe` source.
3. Add API/DB tests for validation, scoping, deletion and installation.
4. Regenerate OpenAPI/client, run focused tests, `make verify-fast`, and `make docs-drift`.

## Progress
- 2026-11-09: Task created after ADR-0069 and the web_recipe slice.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1.
2.
3.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-09T20:20:08+00:00 ingestion: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/migrations/versions/20261109_1200_0018_recipes.py`
- `backend/app/repositories/recipes.py`, `backend/app/services/recipes.py`
- `backend/app/api/v1/recipes.py`, `backend/app/api/v1/sources.py`
- `backend/tests/test_recipes_api_db.py`
- `docs/data-model.md`, `docs/auth-and-api.md`, `openapi.json`, generated client

## Claims
- kind: command_ran
  command: PYTHONPATH=backend:. uv run pytest backend/tests/test_recipes_api_db.py -q
  result: pass — 5 passed
- kind: command_ran
  command: PYTHONPATH=backend:. uv run pytest backend/tests/test_recipes_api_db.py backend/tests/test_fetch_scrape.py backend/tests/test_plugin_web_recipe.py backend/tests/test_plugin_all_events.py backend/tests/test_plugins_sdk.py backend/tests/test_plugins_host.py backend/tests/test_plugins_manifest.py backend/tests/test_ingest_contract.py backend/tests/test_migration_graph.py -q
  result: pass — 86 passed
- kind: gate_passed
  command: make docs-drift
  result: pass — OpenAPI and client clean
- kind: gate_passed
  command: make verify-docs
  result: pass — seam gate, scrub, 109 harness tests
- kind: criterion_met
  criterion: a reader can save, list and delete a validated recipe
  evidence: `test_a_recipe_is_saved_listed_and_deleted`
- kind: criterion_met
  criterion: another user cannot see or delete the recipe
  evidence: `test_a_second_user_cannot_see_or_delete_the_recipe`
- kind: criterion_met
  criterion: a saved recipe installs as a `web_recipe` source
  evidence: `test_a_recipe_installs_as_a_web_source`
- kind: criterion_met
  criterion: a duplicate recipe name is refused
  evidence: `test_a_duplicate_name_is_refused`

## Blockers
- `make verify-fast` reaches 340 passing tests and fails only the two browser-measure tests. The shared Chrome endpoint `127.0.0.1:9333` has another agent's tabs, and `probe.measure` picks the first target, so it measures the wrong page. The failure is environmental, not this change. Rerun after the other agent releases the endpoint.

## Terminal Status
- **Current state:** BLOCKED on the shared browser endpoint. Code, focused tests, docs drift and docs gate pass.
- **Next action:** Release port 9333 or run `make verify-fast` when the other agent is idle.
- **PR:** none yet
- **Merge commit:** none yet

## Verification

``` bash
make verify-fast
```
