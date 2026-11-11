---
id: TASK-DK0212
title: "Unify ingestion around host-owned scrape recipes"
owner: "Dhruv Khatod"
branch: ""
base: "094b3bfa8a144d385eec4fe059829bf5fb9edd95"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-11"
---

## Goal

Unify ingestion around a host-owned scrape capability and declarative recipes: users install data, operators install code. Wire plugin state, enforce the manifest's `produces` contract, make configured plugins treat an empty result as a normal answer, and give the first-party web adapter one shared failure vocabulary.

Done means a JSON recipe can fetch and extract a real listing through `ctx.scrape`, the ingestion contract rejects items outside the plugin's declared `type@version`, plugin state survives between runs, and the existing first-party plugins use the same failure rules.

## Non-goals

- No user-uploaded Python and no sandbox. Code plugins stay operator-only.
- No recipe catalog API or install UI in this slice; the recipe is a source config for the first-party `web_recipe` plugin.
- No production composer work.
- No new dependency; Scrapling is already present.
- No rewrite of `item_versions` or migration.

## Definition

- **Assumptions and readings:** I read this as: build the first vertical slice of the recipe-first ingestion model the owner chose, and remove concrete duplication in the current plugins. The owner chose recipes for users, code for operators, host-owned Scrapling, and the ADR + recipe prototype + fixes slice.
- **Questions asked:** Owner chose (1) recipes for users, code for operators; (2) host-owned scrape capability; (3) ADR + recipe prototype + ingestion fixes, plus debloat where overlap exists.
- **Beyond the ask:** A top professional would make the recipe a typed contract, keep Scrapling behind one host boundary, prove the same recipe behavior without a network, and make the ingestion contract enforce what a plugin declared instead of trusting it.
- **Raw material:** `docs/plugins.md` §§1–8, `docs/extension-seams.md`, `backend/app/plugins/sdk.py`, `backend/app/plugins/host.py`, `backend/app/services/ingest.py`, `backend/app/fetch/__init__.py`, `backend/app/fetch/render.py`, the three built-in plugins, and the `source_state.state` column.
- **Method and tools:** One SDK recipe type, one host `ScrapeService` using Scrapling's selector parser, one first-party `web_recipe` plugin, `ctx.state` read/write through `source_state`, a declared-item contract check, and shared failure mapping. Tests at the recipe parser, plugin, and ingestion service surfaces.
- **Independent proof:** A focused test suite that resolves a recipe against static HTML with no network, a plugin test that produces `article@1` items, an ingestion test that rejects an undeclared `type@version`, a state round-trip test, and `make verify-fast`.
- **Rewritten ask:** Build the ADR and first recipe slice for a unified ingestion path. Users install JSON recipes; code stays operator-only. Add a host-owned `ctx.scrape` capability backed by Scrapling, a `web_recipe` plugin, and the ingestion fixes that make the contract real. Prove it with tests and the gate.

## Plan
1. Add ADR-0069 and the recipe/scrape contract.
2. Wire `ctx.scrape`, `ctx.state`, `produces`, shared failure mapping and the empty-listing rule.
3. Add the first-party `web_recipe` plugin and tests.
4. Run focused suites, `make verify-fast`, and `make verify-docs`.

## Progress
- 2026-11-09: Task created. Owner chose recipes + host-owned Scrapling + the ADR/recipe/fixes slice.
- 2026-11-09: ADR-0069, SDK 1.5 `scrape`, `ScrapeService`, `web_recipe`, state round-trip and
  `produces` enforcement landed. Focused tests, `verify-fast` and `verify-docs` pass.
- Follow-up: `backend/app/plugins/feedparse.py` is still 737 lines; split the block converter
  from feed parsing in a separate task. The duplicate HTTP-status mapping in `all_events` was
  removed in this task.

## Recall
### 2026-11-09T20:10:19+00:00 ingestion: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0069-recipes-for-users-code-for-operators.md`
- `backend/app/plugins/recipe.py`, `backend/app/fetch/scrape.py`
- `plugins/web_recipe/` (manifest, config schema, adapter)
- `backend/app/services/ingest.py`, `backend/app/repositories/sources.py`
- `backend/tests/test_fetch_scrape.py`, `test_plugin_web_recipe.py`, `test_ingest_contract.py`

## Claims
- kind: command_ran
  command: PYTHONPATH=backend:. uv run pytest backend/tests/test_fetch_scrape.py backend/tests/test_plugin_web_recipe.py backend/tests/test_plugins_sdk.py backend/tests/test_plugin_all_events.py backend/tests/test_plugin_rss.py backend/tests/test_plugins_manifest.py backend/tests/test_plugins_host.py -q
  result: pass — 98 passed
- kind: command_ran
  command: PYTHONPATH=backend:. uv run pytest backend/tests/test_ingest_contract.py -q
  result: pass — 2 passed (requires TEST_DATABASE_URL)
- kind: gate_passed
  command: make verify-fast
  result: pass — 335 passed, 3 skipped; svelte-check clean
- kind: gate_passed
  command: make verify-docs
  result: pass — seam gate, scrub and 109 harness tests
- kind: criterion_met
  criterion: a recipe can resolve a listing through the host-owned scrape capability
  evidence: `test_recipe_resolves_text_attr_and_html_fields` and `test_recipe_becomes_an_article_with_a_converted_body`
- kind: criterion_met
  criterion: an item outside the plugin's declared `type@version` is rejected
  evidence: `test_an_item_outside_the_manifest_produces_is_dropped`
- kind: criterion_met
  criterion: plugin state survives between runs
  evidence: `test_plugin_state_round_trips_between_runs`
- kind: criterion_met
  criterion: a configured plugin's empty result is normal
  evidence: `test_an_empty_listing_is_a_normal_answer`

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW. Recipes are user-installable data; code stays operator-only. Scrapling remains host-owned.
- **Next action:** Review ADR-0069 and the recipe contract, then merge.
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
- **Merge commit:** none yet

## Verification

``` bash
make verify-fast
```
