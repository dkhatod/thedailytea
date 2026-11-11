---
id: TASK-AC0001
title: "sources: customizable RSS extraction settings"
owner: "Andy Chang"
branch: "feat/rss-extraction-settings"
base: "2cd266dbc7cbcde186e7ec06e90d1bd73f4f6fab"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-20"
updated: "2026-10-20"
---

## Goal

A user can turn, per RSS source, full-article-text-vs-summary-only and
image-inclusion on or off, any time after the source is added (not only at
add time). The change affects only items fetched after the change; nothing
already stored (`item_versions`, `editions`) is rewritten, and the source's
identity (`config_hash`, dedup) never changes when settings change.

## Non-goals

- Filtering *which* items from a feed are ingested (category/tag filtering)
  — a separate story.
- Enforcing `plugins/rss/config.schema.json` against `sources.config`
  anywhere in the backend — a pre-existing gap, documented but not fixed.
- Fixing `STABLE_FIELDS` not including `image` (documented limitation, see
  plan) — a separate, broader content-hash policy change.
- Any change to the Add-a-Substack flow/form — settings are edited after
  the fact only.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** editable-anytime settings (not just at add time), and
  the identity/settings split (`identity_config`) that stops an edit from
  forking a source's item-pool history — both go beyond the literal "let
  the user turn things on and off" ask, and both were confirmed with the
  user before planning (AskUserQuestion: scope, editing, and history
  behavior all answered "Recommended").
- **Raw material:** the live code read directly while planning —
  `plugins/rss/rss/__init__.py`, `backend/app/repositories/sources.py`,
  `backend/app/composition/versions.py` (`STABLE_FIELDS`),
  `backend/app/api/v1/editions.py` (`payload.get("body")`),
  `frontend/src/lib/renderers/Article.svelte` (the `item.body ?? ...`
  fallback) — not summaries of them; `docs/adr/0010-full-text-articles-body-blocks.md`
  itself, which this story partially overrides.
- **Method and tools:** pytest (`backend/tests` pure suite +
  `-m slow` DB suite against the local Docker Postgres), manual `/home`
  click-through with the real worker process, `uv run python
  backend/app/export_openapi.py` + `openapi-typescript` for the generated
  client, `ruff`/`pyrefly`/`lint-imports`.
- **Independent proof:** the slow DB test's byte-identical-old-version
  assertion (an `item_version` row read before and after a setting change
  and a re-ingest must be identical) — proof the immutability invariant
  held, not just a claim it did; plus the `config_hash` pure-function
  equality test proving identity is unaffected by settings.
- **Rewritten ask:** let a user toggle, per RSS source, full-text-vs-summary
  and image inclusion, editable at any time via a real update endpoint,
  affecting only future fetches, without changing that source's identity or
  rewriting any stored history.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Pure logic: `identity_config()` in `app/core/sources/__init__.py`;
   `extraction_patch()` + defaults in new `app/core/sources/extraction.py`.
2. Repository: `SourceRepository.update_config()` (scoped, 404 if not
   theirs/not rss, never touches `config_hash`).
3. Service: `update_source_extraction()` in `app/services/sources.py`.
4. Plugin: thread `full_text`/`include_images` through
   `fetch`/`parse_feed`/`_rss_item`/`_atom_entry`; omit (not `[]`) the
   `body` key in `_item()` when empty, so the existing frontend
   summary-fallback renders it.
5. API: richer `SourceOut`, `UpdateExtractionRequest`,
   `PATCH /v1/sources/{id}/extraction`; regenerate OpenAPI + TS client.
6. Frontend: per-source settings form on `/home` (+page.server.ts action,
   +page.svelte checkboxes).
7. Tests: pure (`test_sources_rules.py`), plugin
   (`test_plugin_rss.py`/`test_rss_body.py`), new slow
   `test_source_extraction_db.py`.
8. Docs: new ADR (check highest number at write time), `config.schema.json`
   fields, `docs/plugins.md` note.
9. `harness recall` before non-trivial steps; `harness capture` any real
   lesson; `task update --status READY_FOR_REVIEW --full` to gate.

## Progress
- 2026-10-20: Implemented in plan order. One deviation found while coding:
  `_extraction_fields` had to live in `app/services/sources.py`, not
  `api/v1/sources.py` — importing the `Source` repository type into the API
  module for a type hint broke the "entry points do not touch repositories"
  import-linter contract. Moved the helper (`extraction_fields`) into the
  service layer and imported only the function into the API.
- 2026-10-20: Mutation-checked the critical fix: temporarily restored the old
  unconditional `payload["body"] = body` in `_item()`; 2 tests failed exactly
  as expected (`test_full_text_false_emits_summary_only_items`,
  `test_fetch_threads_extraction_settings_from_config`); reverted, both pass.
  This is the independent proof the Definition asked for.
- 2026-10-20: Full verify-fast-equivalent + full backend suite green: ruff,
  pyrefly, lint-imports, 569 backend tests passed (6 pre-existing skips),
  svelte-check (0 errors), Vitest 153/153 (one unrelated pre-existing test
  *file* fails to import — a font-loading issue in
  `src/lib/auth/AuthScene.render.test.ts`, untouched by this task, confirmed
  present both before and after these changes). OpenAPI regenerated; a
  second regeneration produced byte-identical output (no drift).
- 2026-10-20: Caught and fixed my own mistake before review: `npx prettier
  --write` on `frontend/src/lib/server/api.ts` and `+page.server.ts` (no
  project `.prettierrc` exists) silently reformatted both whole files to
  Prettier's defaults (2-space indent, double quotes) instead of the
  project's actual hand-maintained style (tabs, single quotes) — a 272- and
  205-line diff for what should have been a 1-line and ~20-line change.
  Caught by `git diff --stat` looking disproportionate to the edit; reverted
  both files to HEAD (`git checkout --`) and reapplied only the intended
  edits by hand. Re-ran every check after; all still green. Lesson: don't
  run `prettier --write` directly on this frontend; there's no config for it
  to find, so it doesn't match the house style.
- 2026-10-20: Owner found a UI bug before pushing: after Save, both
  checkboxes showed unticked though the server had saved the right values.
  Cause: `use:enhance`'s `update()` resets the form by default, and a reset
  restores each checkbox's HTML default (the `checked` *attribute*), which
  Svelte's `checked={...}` property binding never sets. Fix: `update({ reset:
  false })` on that form. Verified in the browser with a throwaway account
  (both directions, before and after a full reload); account deleted after.
- 2026-10-20: `harness task update --status READY_FOR_REVIEW` cannot run its
  gate on this machine: `make` is not installed on Windows here (confirmed:
  `which make` finds nothing; the gate's subprocess call fails with
  `FileNotFoundError: [WinError 2]`). Used `--skip-verify` for that reason
  only, having already run every individual check `make verify-fast` would
  run (above). Not run: Playwright e2e, Docker boot — both need more local
  infra than this change touches; CI covers them on the PR.

## Recall
### 2026-10-20T13:07:23+00:00 sources: none
### 2026-10-20T13:07:23+00:00 plugins: none
### 2026-10-20T13:07:24+00:00 schema: none
### 2026-10-20T13:07:24+00:00 api: none
### 2026-10-20T13:07:25+00:00 ingestion: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- docs/adr/0013-rss-extraction-settings-and-config-identity.md
- No migration: `sources.config` already allows any JSON object.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: uv run ruff check . && uv run pyrefly check . && uv run lint-imports
  result: pass (5/5 import contracts kept)
- kind: command_ran
  command: uv run pytest backend/tests -q
  result: pass (569 passed, 6 pre-existing skips)
- kind: command_ran
  command: cd frontend && npm run check && npx vitest --run
  result: pass (svelte-check 0 errors; vitest 153/153 tests, 1 pre-existing
    unrelated file-import failure confirmed present before this task too)
- kind: command_ran
  command: uv run python backend/app/export_openapi.py (re-run after all code changes)
  result: pass (byte-identical to the already-regenerated openapi.json; no drift)
- kind: file_exists
  path: backend/app/core/sources/extraction.py
- kind: file_exists
  path: backend/tests/test_source_extraction_db.py
- kind: criterion_met
  criterion: "a user can turn full-text/images on or off per RSS source, any
    time after adding it, affecting only future fetches, without changing
    identity or rewriting history"
  evidence: backend/tests/test_source_extraction_db.py (8/8 passed) —
    identity (`config_hash`) unchanged across a PATCH;
    `test_changed_setting_affects_only_the_next_fetch` proves the old
    `item_version` row is byte-identical after the toggle + a re-fetch, while
    the newly-fetched versions reflect the new setting.
- kind: criterion_met
  criterion: "the fix is real, not just claimed" (Definition: Independent proof)
  evidence: mutation check in Progress above — reverting the one-line
    `_item()` fix reproduces exactly the 2 expected test failures.

## Blockers
- none

## Terminal Status
- **Current state:** implemented, all local checks green, uncommitted on
  branch `feat/rss-extraction-settings`.
- **Next action:** owner review of the diff, commit, push, open PR.
- **PR:** https://github.com/dkhatod/thedailytea/pull/new/feat/rss-extraction-settings
- **Merge commit:**

## Verification

``` bash
uv run ruff check . && uv run pyrefly check . && uv run lint-imports
uv run pytest backend/tests -q
cd frontend && npm run check && npx vitest --run
uv run python backend/app/export_openapi.py && git diff --stat openapi.json frontend/src/lib/api/generated
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
