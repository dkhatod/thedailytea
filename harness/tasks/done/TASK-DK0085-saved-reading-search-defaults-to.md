---
id: TASK-DK0085
title: "Saved-reading search defaults to printed reading"
owner: "Dhruv Khatod"
branch: ""
base: "ebb10cbbd0967a11728d678d285f7769d451c91e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "notebook"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-31"
updated: "2026-10-31"
---

## Goal

Saved-reading search returns what the system has printed for the account by
default. `POST /v1/items/search` gains `seen_only` (default `true`) that requires
an owned `profile_item_seen` row; the notebook picker shows it as a removable
"Seen only" chip, so the whole stored pool stays one click away. ADR-0035 records
why, because this narrows ADR-0028's account-wide pool.

## Non-goals

No migration, no new index, no change to matching, ordering, cursor validation,
latest-version selection or the response shape. Not a new search engine, not
fuzzy/semantic search, no change to what preview or attach do.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Keep the escape hatch explicit rather than silently
  shrinking discovery, and make the filter's meaning legible in the empty state
  ("no printed reading matches"), so a reader can tell the difference between
  "nothing matches" and "I am filtering".
- **Raw material:** `docs/data-model.md` §6 (a `profile_item_seen` row means
  "shown in a stored edition", not "read"), `docs/adr/0028-...md` (the pool
  scope this narrows), `backend/app/repositories/item_search.py`,
  `backend/app/schemas/item_search.py`, `frontend/src/lib/notes/SourceDiscovery.svelte`.
- **Method and tools:** TDD on both sides: SQL-level tests against the real
  Postgres fixture (default excludes unprinted, `seen_only: false` returns it,
  a second paper of the same account counts), then the generated OpenAPI client,
  then the picker. Regenerate with `make docs-openapi`.
- **Independent proof:** `backend/tests/test_item_search.py` proves the SQL and
  the scoping; a Playwright case proves the chip defaults on, says what it means,
  and sends `seen_only: false` when clicked; `make verify-fast` + `verify-docs`.
- **Rewritten ask:** When I find a saved reading, only look at what the system
  made for me unless I explicitly ask for everything.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. ADR-0035 (proposed): keep the pool scope, add one removable filter that
   defaults to printed reading.
2. Backend: schema field, repository predicate, service wiring, tests; regenerate
   OpenAPI + the typed client.
3. Picker: "Seen only" chip with a visible note, honest empty state, tests.

## Progress
- 2026-10-31: Owner chose the default-on filter over a hard restriction (ADR-0035).
- 2026-10-31: Backend done: `seen_only` defaults true; the SQL adds an owned
  `profile_item_seen` EXISTS. Two existing tests opted into `seen_only: false`
  because they describe the pool, and `SWEEP_OWNED` now clears
  `profile_item_seen`/`profile_sources`/`profiles` before the rows they pin.
- 2026-10-31: Picker chip done; the filter note says which reading is in scope
  and the empty state names the filter.

## Recall
### 2026-10-31T18:36:19+00:00 schema: INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0035-saved-reading-search-defaults-to-printed-reading.md`
- `backend/app/schemas/item_search.py`, `backend/app/services/item_search.py`,
  `backend/app/repositories/item_search.py`
- `openapi.json`, `frontend/src/lib/api/generated/client.ts` (regenerated)
- `frontend/src/lib/notes/SourceDiscovery.svelte`
- Tests: `backend/tests/test_item_search.py`, `backend/tests/test_notes_api.py`,
  `frontend/src/lib/api/itemSearch.test.ts`, `frontend/tests/notebook/discovery.e2e.ts`

## Claims
- kind: command_ran
  command: uv run python -m pytest backend/tests -q -m slow
  result: pass (369 passed)
- kind: command_ran
  command: cd frontend && npx playwright test tests/notebook/discovery.e2e.ts -g "seen filter"
  result: pass
- kind: criterion_met
  criterion: Search returns printed reading by default
  evidence: `test_search_defaults_to_what_the_paper_printed` — default returns the
    printed item only; `seen_only: false` returns both; a second paper of the same
    account also makes an item "printed"
- kind: criterion_met
  criterion: The filter is visible and removable
  evidence: discovery e2e — chip `aria-pressed="true"` by default, and a click
    sends `seen_only: false`

## Blockers
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
