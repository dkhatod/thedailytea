---
id: TASK-DK0092
title: "Draw placed items from facets"
owner: "Dhruv Khatod"
branch: ""
base: "2e91b710af4d737d344cea49e1fb4c0db19b0b3f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0091"]        # needs the facet record and the look registry
created: "2026-11-01"
updated: "2026-11-11"
---

## Goal

Make the frontend draw a placed item from facets, not from the raw payload.
`Story` and `Brief` are the only looks in this task. Add a parity test that the
backend look names and the frontend look names are the same set, so a look can
never exist on one side only.

Done means: the reader page renders from facets, and nothing visible changes.
The screenshots are identical.

Design: `docs/looks-and-arrangement-design.md` §4, §5.1, §5.2, §12, §14. This
task is T2 of that design's main track.

## Non-goals

- No new look component. `line`, `row`, `tile` and `agenda` are
  TASK-DK0093.
- No look menu, no width control and no layout change. That is TASK-DK0094.
- No change to the composer, the measure step or the layout format.
- No restyle. This task moves the data source, not the design.

## Definition

- **Beyond the ask:** one component boundary per look, so TASK-DK0093 adds a
  file and a registry row and nothing else. No look component reads an item
  payload directly: the type of the prop makes that impossible. Keep each
  component free of layout maths; it draws what it is given.
- **Raw material:** `docs/looks-and-arrangement-design.md` §5 and §12;
  `frontend/src/lib/reader/PlacedSheet.svelte` and the look components beside
  it; `docs/page-contract.md`; today's render snapshots.
- **Method and tools:** read the Svelte docs through the svelte MCP server
  before editing a component. Svelte 5 runes, typed props. Vitest render tests
  against the existing snapshots. One registry module for look names, generated
  from or checked against the backend list.
- **Independent proof:** the parity test fails if a look name is added on one
  side only. Render tests must pass against the unchanged snapshots, which
  shows no visual change. `make verify-full` covers `svelte-check`, Vitest and
  Playwright.
- **Rewritten ask:** "Feed the reader's look components from facets instead of
  raw payload, prove the two look lists match, and change nothing on screen."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

1. `harness recall --domain frontend --domain rendering --for TASK-DK0092`.
   Read `PlacedSheet.svelte` and its callers first.
2. Look registry on the frontend, plus `looks.parity.test.ts`.
3. Move `Story` to facet props. Render test against today's snapshot.
4. Move `Brief` to facet props. Render test against today's snapshot.
5. `harness task update TASK-DK0092 --status READY_FOR_REVIEW --full`.

## Progress
- 2026-11-01: task created from `docs/looks-and-arrangement-design.md` §15 T2.
- 2026-11-01: Owner answered three questions before coding. (1) Facets travel
  on the wire from the backend; freezing them on the placement stays T3.
  (2) `look` reaches the API in T3, not here. (3) No image-snapshot baselines;
  the unchanged render tests and Playwright prove no visual change.
- 2026-11-01: `EditionItemEntry.facets` is derived **on read** by
  `app/api/v1/editions.py` from `facets.facets_of`, with the `item_versions`
  `published_at` column as the publication-time fallback. Deriving only at
  compose time would leave editions composed earlier without facets, so the
  frontend would need a second adapter of its own. `facets_of` gained the
  keyword-only `published_at` for that; it can complete a *publication* time
  and never supplies a start.
- 2026-11-01: Scope deviation, agreed with the owner. `Story`/`Brief`
  components are **not** built here. The page selects by item type
  (`rendererFor(type)`); switching it to `lookFor` would print every video,
  release and status item through Story/Brief and change the page, against this
  task's own no-visual-change criterion. So T2 moves the *display strings* of
  every renderer onto facets (`title`, `summary`, art `url`, `when`), ships the
  frontend look-name registry and its parity test, and T3 adds the look
  components together with `display.look`. The registry is the seam T3 fills.
- 2026-11-01: `adapt.ts` maps the snake_case view (`when_kind`, `duration_s`)
  to the page shape. `looks/facets.ts` supplies the same view for stored sample
  data, which is the only caller of the fallback.

## Recall
<!-- `harness recall --domain D --for TASK-DK0092` appends one `### ` line per domain. -->

## Artifacts
- backend/app/schemas/editions.py (`FacetView`, `FacetArt`)
- frontend/src/lib/looks/index.ts (names), looks/facets.ts, looks.parity.test.ts
- frontend/src/lib/renderers/facets.render.test.ts

## Claims
- kind: criterion_met
  criterion: the edition API sends one typed facet view per item
  evidence: test_get_edition_returns_facets (title, subtitle, summary, art box,
    published time from the envelope column)
- kind: criterion_met
  criterion: the reader's renderers draw title, summary, art and time from facets
  evidence: facets.render.test.ts — an item whose payload strings differ from
    its facets prints the facet values only
- kind: criterion_met
  criterion: the two look lists cannot drift
  evidence: looks.parity.test.ts reads LOOKS from the backend table
- kind: criterion_met
  criterion: nothing visible changes
  evidence: the existing render tests and the full Playwright suite pass
    unchanged; the facet values equal the payload values they replace
- kind: criterion_met
  criterion: sample editions still render without a facets field
  evidence: looks/facets.ts documents the envelope fallback; adapt.test.ts
    covers the absent and malformed cases
- kind: gate_passed
  claim: make verify-full
  evidence: 371 Playwright passed, Vitest 1008, backend fast suite, OpenAPI
    drift and svelte-check clean

## Blockers
- none

## Terminal Status
- **Current state:** ready for review
- **Next action:** TASK-DK0093 adds the four look components and freezes the
  resolved look and facets on the placement
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-full
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
