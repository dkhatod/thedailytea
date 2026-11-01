---
id: TASK-DK0107
title: "Search the source picker, group the source list"
owner: "Dhruv Khatod"
branch: ""
base: "fe31da9325901f1dc518a18bfb40ba2fc5bdeacf"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "layout"
depends_on: ["TASK-DK0102"]
created: "2026-11-01"
updated: "2026-11-01"
---

## Goal

Make choosing a source work at 10,000 follows, on both surfaces.

Done means: a section's source picker is a search over a grouped list that
never renders every source, `/sources` groups by tag before it lists names, and
a reader can reach a source by typing a name or a tag.

## Non-goals

- No change to routing rules: tags first, pins second (TASK-DK0102).
- No bulk assignment, no matrix of source by section.
- No new endpoint if the existing paginated source read serves the search.

## Definition
- **Beyond the ask:** the picker must show *why* a source is here (its tag, or
  a pin) and what removing it would do. Rendering 10,000 checkboxes is the
  failure the task exists to prevent, so the list is virtual or paged, and the
  search runs on the server when the pool is large. An empty search result must
  offer the tag that would route it.
- **Raw material:** `frontend/src/routes/sources/+page.svelte` and
  `+page.server.ts`, `frontend/src/lib/paper/SourceManager.svelte`,
  `frontend/src/routes/papers/[slug]/settings/+page.svelte` (`sourcesShown`),
  `backend/app/api/sources.py` (paging and search), `docs/data-model.md`,
  TASK-DK0102's coverage helpers, `docs/composer-extensibility.md` §9.
- **Method and tools:** test-driven at the surface. Reuse the existing paged
  read; add a server-side search parameter only if none exists. Debounce and
  keep the chosen source visible while the query changes. Playwright with a
  fake pool of thousands proves the DOM stays bounded.
- **Independent proof:** `make verify-full`. A Playwright test with a large
  fake pool asserts the rendered source rows stay under a fixed bound and that
  search finds a source by name and by tag. Keyboard-only path passes.
- **Rewritten ask:** "Replace the flat source checkbox list with a bounded,
  searchable, grouped picker on both surfaces, and prove the DOM does not grow
  with the number of follows."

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
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- design: ADR-0043 (`docs/adr/0043-the-paper-settings-surface.md`)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>

## Blockers
- none

## Terminal Status
- **Current state:** NOT_STARTED. Review recorded in ADR-0043.
- **Next action:** step 1 of the Plan.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
