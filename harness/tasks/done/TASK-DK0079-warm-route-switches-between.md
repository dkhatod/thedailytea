---
id: TASK-DK0079
title: "Warm route switches between paper and notebook"
owner: "Dhruv Khatod"
branch: ""
base: "24b694c0a17148f0a298b9d6fb9907fb065493ac"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-31"
updated: "2026-10-31"
---

## Goal

Moving between the paper and the notebook is a paint, not a round trip. Done means
the article → notebook and notebook → paper switches reuse already-fetched route
code and data, so the click issues no route-data request, and a repeat visit warms
the route again.

## Non-goals

- No client-side mirror of the notes or the edition: SvelteKit's own preload cache
  stays the one owner of route data.
- No change to what a route loads, only when.
- No service-worker prefetching of unrelated routes.
- Not an article-content cache: a resumed article still reads its own marks.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** measure the switch instead of assuming which part is slow,
  and cover the touch path too — `data-sveltekit-preload-data="hover"` never fires
  on a finger, so the route code also needs loading eagerly on the link.
- **Raw material:** `src/app.html` (existing hover preload), `src/lib/reader/Reader.svelte`
  (`onMount`, `notebookHref`), `src/lib/reader/ReaderBar.svelte` +
  `ArticleReader.svelte` (the Notebook anchors), `src/routes/notes/+page.svelte`
  (`backHref` from the reading context), `src/lib/notes/NotebookSurface.svelte`
  (the return link), `frontend/AGENTS.md` (Responsiveness).
- **Method and tools:** a Playwright probe that counts requests and timing per
  transition; `preloadData` from `$app/navigation` behind one small module;
  svelte-check, Vitest, the notebook + reader e2e; `make verify-fast`.
- **Independent proof:** the probe's request counts per transition (before/after)
  plus the checked-in suites; the transitions are also exercised by the existing
  e2e that navigate paper → notebook → paper.
- **Rewritten ask:** warm the next route from the page that is likely to leave, for
  both directions, on a short timer rather than an idle callback; load the route
  code eagerly on the Notebook anchors so touch gets it; keep SvelteKit as the
  single owner of the cached data.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Measure: count requests and elapsed time for article → notebook, notebook →
   paper, and a repeat, and confirm the navigation is client-side.
2. `src/lib/nav/preload.ts`: one `warmRoute(href)` that calls `preloadData` on a
   short timer, with no memo of its own.
3. `Reader.svelte` warms `/notes` on mount; `NotebookSurface` warms `backHref` when
   a reading context exists; the Notebook and return anchors get
   `data-sveltekit-preload-code="eager"`.
4. Re-measure, then run svelte-check, Vitest, notebook + reader e2e, verify-fast.

## Progress
- 2026-10-31: measured the baseline. Article → notebook cost 94 ms and 5 requests
  (route chunks, two stylesheets, `/notes/__data.json`); hover preload did not
  fire because the click never hovered. Notebook → paper refetched the edition
  data, and a repeat paper → notebook was cold again.
- 2026-10-31: implemented `warmRoute`. Two findings: an idle callback can lose the
  race when someone lands and immediately leaves, so the warm runs on a 250 ms
  timer; and a preload is *spent* by the navigation that uses it, so remembering
  "already warmed" made the second visit cold — the module keeps no memory and
  relies on SvelteKit's own dedupe.
- 2026-10-31: after, with a 700 ms dwell (a person, not a script): article →
  notebook 58 ms / 0 route requests; notebook → paper 49 ms / 1 request (the
  resumed article's marks); repeat paper → notebook 40 ms / 0 requests.

## Recall
### frontend (2026-10-31)
RULE-010 and the loading/a11y capture recalled; route warming touches navigation only.
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/nav/preload.ts` — `warmRoute`
- `frontend/src/lib/reader/Reader.svelte` — warm `/notes`, one name for the route
- `frontend/src/lib/reader/ReaderBar.svelte`, `ArticleReader.svelte` — eager code
  preload on the Notebook anchors
- `frontend/src/lib/notes/NotebookSurface.svelte` — warm the reading route back

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: command_ran
  command: cd frontend && npx playwright test tests/notebook.e2e.ts tests/reader.e2e.ts
  result: pass — 175 tests, Chromium (no motion work, so Gecko not run)
- kind: command_ran
  command: cd frontend && npx vitest run src/lib src/routes
  result: pass — 863 tests
- kind: criterion_met
  criterion: The article → notebook switch issues no route-data request
  evidence: probe — 58 ms, 0 requests (was 94 ms, 5 requests incl. `/notes/__data.json`)
- kind: criterion_met
  criterion: The notebook → paper switch reuses warm route code and data
  evidence: probe — 49 ms, 1 request (the resumed article's own marks; was 61 ms, 5 requests)
- kind: criterion_met
  criterion: A repeat visit warms the route again
  evidence: probe — repeat paper → notebook 40 ms, 0 requests
- kind: criterion_met
  criterion: Every switch stays a client-side navigation
  evidence: probe — a window marker set before the switches survives all of them

## Blockers
- none. Note for review: a warm that fails (API down) can surface as an error page
  on the next click. That risk already exists with hover preloading, so this change
  adds no new failure class.

## Terminal Status
- **Current state:** READY_FOR_REVIEW
- **Next action:** review `preload.ts` and the two warm call sites
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
