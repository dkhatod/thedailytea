---
id: TASK-DK0089
title: "AllEvents: setup card with URL input, events window, and item limit"
owner: "Dhruv Khatod"
branch: "feat/allevents-source"
base: "f4d993972a581ab774ff3399c716a2fcf2051c13"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-31"
updated: "2026-10-31"
---

## Goal

The AllEvents card shows a plain Add button. Pressing it opens a
settings-style setup card with three fields — a link-or-city input
(`https://allevents.in/<city>` pasted or a bare slug typed), an events
window (all upcoming / today only), and an item limit. Saving creates the
source (identity = the city parsed from the link) and runs the verify
fetch; canceling creates nothing. The same schema-driven form renders in
source Settings, where the link is read-only and the window and limit are
editable.

## Non-goals

- No ranker-based item selection (future task; the limit is a plain cap).
- No city renaming: the city is the source identity, set once at setup.
- No other plugin changes; no API-shape changes (config stays schema-validated JSON).

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** allevents.in slugs are opaque (`/washington` is
  Washington DC), so the input is the URL the user copies from the browser;
  the slug is parsed out and stored as `config.city` (identity unchanged,
  one row per city). Options are schema-driven so the settings card picks
  them up without code.
- **Raw material:** PR #91 code on `feat/allevents-source`:
  `plugins/all_events/` (fetch, config.schema.json),
  `frontend/src/lib/paper/SourceManager.svelte` (add card),
  `frontend/src/lib/settings/SourceSettingsCard.svelte` + `schemaForm.ts`
  (the modular settings form), `backend/app/api/v1/sources.py`
  (`POST /v1/sources/plugin`), in-container render proof of
  `allevents.in/blacksburg/all` (200, 45 items).
- **Method and tools:** extract the schema-driven form from
  SourceSettingsCard into a shared component; extend the plugin with the
  window filter and limit; reuse `detectSource`-style parsing for the
  link input. TDD: plugin tests first (window/limit), then frontend unit
  tests for the parser, then e2e for the setup flow.
- **Independent proof:** `make verify-fast` + `make verify-full` on the
  final revision; e2e covers: Add opens the card, a pasted link saves and
  verifies, cancel creates nothing, settings shows the link read-only
  with editable window/limit; in-container render confirms the plugin
  honors the new config.
- **Rewritten ask:** Rework AllEvents adding into a two-step flow — Add
  button, then a modular settings-style card that takes a link (or slug),
  an events window, and an item limit — and make the same card the
  settings surface, with the link locked after creation.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Plugin: `config.schema.json` gains `window` (all|today, default all)
   and `limit` (integer, default 50); `fetch` filters and caps. Tests.
2. Frontend: shared schema form component extracted from
   SourceSettingsCard (form fields, validation, JSON mode); the setup card
   reuses it in create mode against POST /v1/sources/plugin.
3. SourceManager: AllEvents card becomes an Add button opening the setup
   panel; pasted allevents links in the add field open the same panel
   prefilled. City-only form removed.
4. Settings: link read-only, window/limit editable via the schema (no
   code change needed beyond the schema).
5. Docs (plugins.md), e2e, verify-fast, verify-full, gate.

## Progress
- 2026-10-31: created; owner confirmed create-on-setup-save, city locked
  after setup, window + limit options; URL input preferred over city
  input (opaque slugs).

## Recall
### api (2026-10-31)
- 5034ca4b: services own the call into repositories (thin services hop between API and read repo).
### frontend (2026-10-31)
- ed5c8999: direct parser let clear.token overwrite a typed replacement; clear now applies only without a typed replacement.

## Artifacts
- PR: https://github.com/dkhatod/thedailytea/pull/91 (follow-up commits)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->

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
