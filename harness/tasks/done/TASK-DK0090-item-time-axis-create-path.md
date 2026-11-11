---
id: TASK-DK0090
title: "Item time axis, create-path guards, and the AllEvents revamp"
owner: "Dhruv Khatod"
branch: ""
base: "ba44f3cc3961291ca291857974c1cf95dee38953"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "foundation"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-01"
updated: "2026-11-01"
---

## Goal

Fix the architectural review findings on PR #91: give items a type-declared
**time axis** so an event's start (not its ingest time) drives the window and
the rankers, and make the plugin-source **create path** safe and generic
(secrets refused, schema defaults materialised, identity derived from the
schema, one catalog route). Retire the unused `capabilities` manifest field.

Done means: adding an AllEvents source for "today" on a quiet day keeps the
source; an upcoming event stays selectable; a second configured plugin needs
no frontend component edit; and every gate is green.

## Non-goals

- No paid AllEvents API, no proxy, no per-redirect SSRF check for `ctx.render`
  (documented as an entry-point-only guard instead; the city is schema-bound).
- No new composer stage; the time axis is a field on `ItemRef`, not a stage.
- No plugin-supplied renderers, no image capture, no cookie warmth.
- No `data_class` retirement (still reserved for sharing).

## Definition

- **Beyond the ask:** the review found the same class of defect three times — a
  rule that belongs to one layer was written in another (a stale-event filter
  in SQL, a time axis missing from the composition contract, a config built by
  regex in a form action). Fix each at its owner and put the shared rule in one
  module, so the next plugin inherits behaviour instead of copy-paste.
- **Raw material:** PR #91 code; `docs/composition.md` §2/§3/§5 (pipeline,
  rankers, reason codes); `docs/plugins.md` §2/§4.1/§6; `AGENTS.md` hard
  invariants; `app/composition/pipeline.py` (`ItemRef.clock`),
  `app/repositories/editions.py::load_pool` (the SQL over-event rule),
  `app/core/sources/settings.py` (`apply_update` guards that creation lacked),
  `plugins/all_events/` (config schema, date parse), and the failing gate:
  `make verify-docs` (no recall record for `plugins`, `schema`).
- **Method and tools:** TDD per skill — write the failing test first (quiet-day
  "today" add keeps the source; a future event is selectable in a later
  edition; `configFromForm` types a checkbox; secrets refused at creation).
  Then implement. `zoneinfo` for the site clock (stdlib). Reuse
  `schemaForm.ts` instead of new parsing. One ADR for the time axis (composition
  is a gated tier).
- **Independent proof:** `make verify-fast`, `make verify-full`,
  `make verify-docs` on the final revision; the e2e suite drives a successful
  setup-card save against a fake API that loads the **real**
  `plugins/all_events/config.schema.json`, so schema drift is a test failure;
  a compose-service test proves a future event prints in a later edition.
- **Rewritten ask:** apply the review fixes: a type-declared item time axis with
  a `soonest_first` ranker a section can choose; plugin timezone support so
  "today" and `starts_at` are truthful; creation that refuses secrets, applies
  schema defaults, derives identity from the schema, and never deletes a source
  for a legitimately empty window; one plugin catalog route with one model;
  `capabilities` retired; docs, fixtures and gate wiring updated to match.

## Plan
1. `app/composition/itemtime.py`: type→payload time key, `parse_event_time`,
   `is_current` (the 12h grace, one home), `clock_for`. `ItemRef.event_at`,
   `clock` uses it. `load_pool` computes it in Python with the injected clock
   and drops the SQL rule. New `soonest_first` ranker + `rank_soonest` reason.
2. Plugin: `timezone` config property; wall clock interpreted in that zone;
   "today" compares in that zone; invalid config → `schema_violation`.
3. Sources: `validate_create` (refuses secrets, applies defaults);
   `identity_config(plugin_id, config)`; unknown plugin → 404; verify wait from
   the manifest `timeout_s`; `allow_empty` for configured plugins.
4. API: `GET /v1/plugins` only (one model), `AddSourceResponse`; regen OpenAPI
   and the TS client.
5. SDK/manifest: retire `capabilities`.
6. Frontend: identity from the first `readOnly` field; one `parseAllevents`;
   `configFromForm(schema, form)`; success closes the card; platform groups
   from `plugin_id`; dead code removed.
7. Tests/fixtures: real schema in the fake API, `POST /v1/sources/plugin`,
   success + settings e2e, quiet-day and second-edition compose tests.
8. Docs: composition.md, plugins.md, ADR-0036 amendment, ADR-0037, seams, CI
   seam gate. Then the three gates and the stale claims in DK0088/DK0089.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Progress
- 2026-11-01: created from the PR #91 architectural review; owner answered
  three questions: (1) add the item time axis, offered to the user through a
  section ranker, (2) go ahead with the full fix list and revamp, (3) retire
  `capabilities` rather than keep an unused reserved field.
- 2026-11-01: implemented all of it (see Artifacts). Two follow-on defects
  surfaced while doing it: the `PluginHost` never registered a plugin module
  in `sys.modules` (any module-level `@dataclass` was silently skipped), and
  the onboarding `GET /v1/onboarding/catalog` route had to be re-added when the
  plugins route moved. Both are fixed and covered.

## Recall
### 2026-11-01T04:47:54+00:00 plugins: INBOX
### 2026-11-01T04:47:54+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-01T04:47:54+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-01T04:47:54+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-01T04:47:54+00:00 fetch: INBOX
### 2026-11-01T04:47:54+00:00 sources: none
### 2026-11-01T04:47:54+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- ADR: docs/adr/0037-item-time-axis.md (new); docs/adr/0036 amended
  (entry-point-only SSRF guard, budget derived from the manifest,
  `capabilities` retired).
- backend/app/composition/itemtime.py (new): the type-declared time axis, one
  home for parse, "current" and the clock.
- backend/app/composition/pipeline.py: `ItemRef.event_at`; `clock` reads the
  axis.
- backend/app/repositories/editions.py: `load_pool(now=...)` applies the
  current-item rule in Python; the SQL branch, the hardcoded
  `interval '12 hours'`, `now()` and the unguarded `::timestamptz` cast are gone.
- backend/app/rankers/__init__.py: `soonest_first` + `rank_soonest`.
- backend/app/services/compose.py: passes the injected clock to `load_pool`.
- plugins/all_events/: `timezone` config; zone-correct `starts_at` and "today";
  typed `Config`; a present-but-wrong value is `schema_violation`; the plugin no
  longer owns "over".
- backend/app/core/sources/settings.py: `with_defaults`, `validate_create`
  (secrets refused, defaults applied).
- backend/app/core/sources/__init__.py: `IDENTITY_KEYS` per plugin;
  `identity_config(plugin_id, config)`.
- backend/app/services/sources.py: `add_configured` uses `catalog_entry`
  (404 unknown plugin) + `validate_create`; `verify_new_source(allow_empty)`;
  `verify_wait_s` from the manifest `timeout_s`.
- backend/app/api/v1/plugins.py (new): `GET /v1/plugins`, one `PluginOut`.
- backend/app/api/v1/sources.py: `AddSourceResponse`; `/v1/plugins/{id}`
  removed; the plugin add passes `allow_empty`.
- backend/app/plugins/host.py: register the plugin module in `sys.modules`.
- backend/app/plugins/{sdk,manifest}.py: `capabilities` retired.
- frontend: `settings/pluginSetup.ts` (identity affordance registry),
  `schemaForm.ts` (`configFromForm`, `identityField`, `SETUP_FIELD_PREFIX`),
  `SourceSetupCard.svelte` (identity from the schema, redirect on success),
  `SourceManager.svelte` (platforms from the loaded plugins, dead code gone),
  `paper/sources.ts` (one `parseAlleventsCity`, `groupOf`/`PLUGIN_GROUPS`),
  `server/sourceActions.ts` (catalog-driven create).
- frontend/tests/fake-api.mjs loads the plugin's real config schema.

## Claims
- kind: command_ran
  command: make verify-fast
  result: pass (final revision; ruff, pyrefly 0 errors, import-linter, 824 fast
    tests, svelte-check 0 errors)
- kind: command_ran
  command: make verify-full
  result: slow backend tests and vitest pass; Playwright 371 passed, 1 failed —
    the pre-existing onboarding.e2e.ts:20 flake (passes 4/4 in isolation, fails
    the same way on the pre-change baseline).
- kind: command_ran
  command: cd frontend && npx playwright test src/routes/sources
  result: pass (33 tests, incl. the new success and refused-create setup cases)
- kind: command_ran
  command: make verify-docs
  result: pass (seam gate: composition/plugins/schema/api recorded; scrub clean;
    102 harness tests)
- kind: criterion_met
  criterion: Adding an AllEvents source with `window: today` on a quiet day
    keeps the source
  evidence: test_source_plugin_add_db.py::test_a_quiet_day_with_the_today_window_keeps_the_source
- kind: criterion_met
  criterion: An upcoming event stays selectable after its first edition
  evidence: test_composition_pipeline.py::test_an_upcoming_event_is_inside_the_window_however_old_it_is,
    test_compose_service.py::test_an_upcoming_event_is_still_selectable_a_week_later
- kind: criterion_met
  criterion: A section can order upcoming events by their start
  evidence: rankers `soonest_first` / reason `rank_soonest` (test_rankers.py)
- kind: criterion_met
  criterion: A second configured plugin needs no frontend component edit
  evidence: pluginSetup.test.ts (fallback from the schema's readOnly field),
    sources.test.ts (groupOf for an unknown plugin id), schemaForm.test.ts
    (configFromForm by field kind)
- kind: criterion_met
  criterion: Creation refuses a secret and materialises schema defaults
  evidence: test_source_settings_rules.py create suite;
    test_source_plugin_add_db.py::test_creation_stores_the_schema_defaults_explicitly
- kind: criterion_met
  criterion: The setup card's success path is proven against the plugin's real
    schema
  evidence: fake-api loads plugins/all_events/config.schema.json;
    setup-card.e2e.ts (success + refused create); setup-card.render.test.ts
- kind: criterion_met
  criterion: One plugin catalog route, one model
  evidence: openapi.json has GET /v1/plugins only; /v1/onboarding/plugins and
    /v1/plugins/{id} are gone

## Blockers
- none. Known, accepted, documented: `ctx.render`'s SSRF guard is
  entry-point-only (ADR-0036), which is safe while the URL comes from a
  schema-constrained slug.
- Pre-existing flake: `frontend/tests/onboarding.e2e.ts:20` fails under a full
  parallel run and passes in isolation; it fails the same way on the pre-change
  baseline. Untouched by this task.

## Terminal Status
- **Current state:** Implemented and verified; gated to READY_FOR_REVIEW.
- **Next action:** review the diff; merge the ADR-0037 decision with it.
- **PR:** https://github.com/dkhatod/thedailytea/pull/91
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
