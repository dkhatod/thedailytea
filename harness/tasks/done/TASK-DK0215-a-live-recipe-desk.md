---
id: TASK-DK0215
title: "a live recipe desk: read the page once, ask it many times"
owner: "Dhruv Khatod"
branch: ""
base: "f12d5997b131ec87cf96a239c1d276067c66788f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-11"
---

## Goal

The recipe editor answers while the reader types. One press of “Read the page”
holds the page open; every selector edit then resolves against it in a few
milliseconds and the result appears beside the form. The editor also shows what
is on the page — the repeated blocks and the fields inside them — as choices the
reader can click, so no selector has to be typed.

Done means: a probe of a warm page returns in under 100 ms locally, a reader who
pastes an address and clicks two suggestions gets a working recipe without
typing CSS, and the existing server-action preview still works with JavaScript
off.

## Non-goals

- No new dependency, no headless-browser-per-keystroke, no websocket.
- No shared/distributed page cache: a warm page lives in one process, and a miss
  is a transparent re-read, never an error the reader has to clear.
- No learner/adaptive extraction (Scrapling's `find_similar` is used as-is, not
trained).
- Not the composition workbench, not the paper, not the ingest path: the probe
  resolves selectors, it does not fetch a source.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The ask is to take the round trip out of recipe
  writing: feedback while typing, side by side, and a view of what on the page is
  queryable at all. I read “show what is queryable” as an inventory of the page’s
  repeated blocks and the fields inside one block, offered as clickable choices;
  the reader said “the easier it is for a non power user the better”, and a bare
  CSS input is the power-user artefact. Two interpretations of “live” existed:
  (a) re-run the whole preview on a debounce, and (b) split reading the page from
  asking it things. I chose (b); (a) pays a network round trip per keystroke and,
  in render mode, a browser launch.
- **Questions asked:** none needed — the owner named the outcome and said to
  continue. Two forks were recorded and decided, both reversible: fetching moves
  out of the keystroke loop (a warm page token), and the pickers sit beside the
  selector inputs rather than replacing them, so the power-user path and the
  no-JS path both survive.
- **Beyond the ask:** separate fetching from querying, which is the whole point.
  Today one press is one outbound read; after this, reading is once and asking is
  ~3 ms of CPU. That is what makes the inventory possible at all — to answer “what
  is queryable” the server must hold the document, and once it holds it the
  question is cheap. The inventory, not the live preview, is the answer for a
  non-power-user: they click a headline and never see a selector.
- **Raw material:** `backend/app/fetch/scrape.py` (the one selector path),
  `ScrapeField.css()` in `backend/app/plugins/sdk.py`, Scrapling 0.5 `Selector`
  (`css`, `children`, `attrib`, `generate_css_selector`, `find_similar`), the
  existing preview service and its tests, ADR-0069, and two real listing pages
  saved as fixtures rather than invented markup.
- **Method and tools:** Scrapling for resolution and for the inventory; a bounded,
  per-user, disposable page-tab cache; `{code, params}` reasons for every
  suggestion, rendered into words in the UI; a debounced client loop with
  `AbortController` and a 410 re-read path; Svelte 5 runes; vitest for the state
  machine; a browser run for the round trip.
- **Independent proof:** a backend test that a probe resolves the same items as
  the real scrape path on a saved page with no network; a test that a token from
  another user and an expired token both return 410; a vitest suite for debounce,
  abort and re-read; and a measured probe round trip in the browser, printed in
  the task evidence.
- **Rewritten ask:** “Make the recipe editor live and side by side: read the page
  once, then answer every keystroke against it, and show which repeated blocks
  and fields on that page are queryable as one-click choices, so a reader who
  knows nothing about CSS can build a recipe. Prove it with a probe that never
  touches the network, a tenant boundary test, and a measured round trip.”

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `ScrapeService.resolve(html, url, status, recipe)` — resolve a recipe against a
   document the host already has. `scrape()` calls it, so preview, ingest and the
   live desk share one selector path.
2. `recipe_tabs.py` — a bounded, per-user, disposable store for one open page
   (`open`, `lookup`, TTL + LRU + byte cap). One job: keep a document warm.
3. `recipe_outline.py` — the inventory: item candidates (repeated blocks, scored
   and carrying `{code, params}` reasons) and field picks (selector, attribute,
   real sample value, match count over the first items).
4. `recipe_preview.py` — `inspect_page(url, mode)` and `probe_page(token, recipe,
   outline)`, reusing `_preview_items`; 410 `page_expired` when the tab is gone.
5. `api/v1/recipes.py` — `POST /recipes/inspect`, `POST /recipes/probe`. Inspect
   spends the existing 60/hour budget; probe costs no rate write.
6. Frontend: `live.svelte.ts` (debounce, abort, re-read, one owner for the read),
   `RecipePageMap.svelte` (what the page offers), `RecipeClippings.svelte`
   (extracted from the editor), and a slimmer `RecipeEditor.svelte`.
7. Docs: ADR-0069 addendum (the warm page and its memory bound), `docs/auth-and-api.md`.
8. Gate: `make verify-fast`, `make verify-docs`, `make docs-drift`, vitest, and a
   browser run of the live loop.

## Progress
- 2026-11-09: Framed. Read the three costs apart: one outbound read (a browser
  launch in render mode), one selector pass, one render. Split the first two.
- 2026-11-09: Backend. `ScrapeService.read` + `resolve_document` make one
  selector path; `recipe_tabs` holds one page per reader (10 min, 3 per reader,
  24 per worker, 6 MB cap); `recipe_outline` derives the repeated blocks and the
  fields inside one; `recipe_desk` owns inspect + probe; two routes. Probe runs
  in a worker thread so a keystroke never waits on the event loop.
- 2026-11-09: Measured the outline on four real pages and rewrote it four times.
  Rejected after measurement: shared-word ratio, link-text share, rarest class
  token. Adopted: one headline per block, else few links and prose. The Verge
  went from "Navigation Drawer" first to its real story list first.
- 2026-11-09: The owner chose a standalone workspace with the form left and the
  proof right. `/recipes` now drops the Masthead and carries a workbar; the
  saved-recipe drawer became a picker in that bar.
- 2026-11-09: Frontend. `live.svelte.ts` owns the draft and the open page with
  one probe in flight and a 240 ms debounce; `RecipeWorkspace` places the two
  panes; `RecipeClippings` and `RecipePageMap` are the two halves of the proof.
  `RecipeEditor` went from 1188 lines to 1030 with the dead preview styles gone.
- 2026-11-09: Verified. `make verify-fast` (exit 0), `make verify-docs` (exit 0,
  after the LWN fixture stopped looking like a set of addresses), `make
  docs-drift` (exit 0 on the clean tree). 14 outline tests, 11 desk tests, 6 tab
  tests, 12 vitest cases for the loop, 3 Playwright cases.
- 2026-11-09: Ran the workflow for real on theverge.com and it found two defects
  a fast local network hides: an edit made while a probe was in flight was
  dropped, and an edited address left the proof showing the previous page. Both
  fixed on both sides, both with a test that fails without the fix. The same run
  cut two near-duplicate rows (nested wrappers of one card) and stopped offering
  a nav menu as the first block.

- <date>: <what happened, what was decided>

## Recall
### 2026-11-09T21:27:55+00:00 fetch: INBOX
### 2026-11-09T21:44:12+00:00 plugins: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-09T21:44:12+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-09T21:44:12+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0069-recipes-for-users-code-for-operators.md` — the addendum that
  records the warm page, its bounds and the rejected alternatives.
- `docs/auth-and-api.md` — `POST /recipes/inspect` and `POST /recipes/probe`.
- `backend/app/services/recipe_tabs.py`, `recipe_outline.py`, `recipe_desk.py`,
  `backend/app/fetch/scrape.py` (`read` + `resolve_document`).
- `backend/tests/fixtures/recipes/{ars,lwn}-listing.html` — two real listing
  pages, trimmed.
- Commits `b2daf01`, `2deb9d4`.

## Claims
- kind: gate_passed
  gate: make verify-fast
  result: pass
- kind: gate_passed
  gate: make verify-docs
  result: pass
- kind: gate_passed
  gate: make docs-drift
  result: pass
- kind: criterion_met
  criterion: a probe of a warm page returns in under 100 ms locally
  evidence: 4 ms on theverge.com, 2 to 4 ms on the three fixture pages
  (`backend/tests/test_recipe_desk.py`, and the live run in the Progress note)
- kind: criterion_met
  criterion: a reader who pastes an address and clicks two suggestions gets a
  working recipe without typing CSS
  evidence: >-
  theverge.com: read, six blocks offered, first pick fills url/title/body/image
  at 12/12, probe returns 12 stories; Playwright case
  `frontend/src/routes/recipes/live.e2e.ts` clicks a pick and asserts the field
  fills without a second read
- kind: criterion_met
  criterion: the existing server-action preview still works with JavaScript off
  evidence: >-
  the `?/preview` action and `enhance({ cancel })` keep the form path; the proof
  pane renders `preview.items` when the desk has not answered
- kind: criterion_met
  criterion: a token from another reader and an expired token both re-read
  evidence: >-
  `backend/tests/test_recipe_desk.py::test_another_reader_gets_a_re_read_not_a_result`
  and `::test_an_expired_page_is_a_re_read`
- kind: criterion_met
  criterion: the newest edit always wins, even when it lands during a probe
  evidence: >-
  `frontend/src/lib/recipes/live.test.ts::runs an edit that arrived while a probe
  was in flight`; it fails when the re-run is removed
- kind: criterion_met
  criterion: the proof never describes a page the form no longer points at
  evidence: >-
  client `live.test.ts::stops answering when the address changes, and says why`
  plus `live.e2e.ts::editing the address stops the proof`; server
  `test_recipe_desk.py::a_probe_for_another_address_is_a_re_read_not_an_answer`
  (410)
- kind: command_ran
  command: npx playwright test src/routes/recipes/live.e2e.ts
  result: pass (3 tests)
- kind: command_ran
  command: npm run test:unit -- --run src/lib/recipes
  result: pass (20 tests)

## Blockers
- None.

## Terminal Status
- **Current state:** READY_FOR_REVIEW
- **Next action:** owner review of the workspace shape and the two panes; then
  merge, and the recipe box stops being a card inside Sources.
- **PR:** not opened yet
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
