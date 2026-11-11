---
id: TASK-DK0119
title: "Choose a source's tags while adding it"
owner: "Dhruv Khatod"
branch: ""
base: "7a33bc158d5cafee31f782df3eb7970b33b7ec36"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-02"
updated: "2026-11-11"
---

## Goal
A reader can name a source's channels in the same breath as pasting the link,
instead of adding it and then opening its tags. The three add endpoints take an
optional `tags` list; the add form and the plugin setup card show the field,
say which tag will be used if it stays blank, and send nothing when it is
blank, so the seeded default still stands.

## Non-goals
- No change to how tags route a section, and no migration: the stored shape
  is the same list of names.
- No change to the "What prints" row in settings. That row goes in the next
  task, now that sources arrive with tags of their own.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** the field explains itself. The placeholder and the hint
  both name the tag a blank field leaves behind, so "what happens if I skip
  this" needs no trip to the docs.
- **Raw material:** `backend/app/services/sources.py` (`normalize_channels`,
  `_follow`), `backend/app/api/v1/sources.py` (the three add models),
  `frontend/src/lib/server/sourceActions.ts`,
  `frontend/src/lib/paper/SourceManager.svelte`,
  `frontend/src/lib/settings/SourceSetupCard.svelte`.
- **Method and tools:** assert at the API surface (the paper's source list)
  and at the rendered form (Playwright), not on the helpers.
- **Independent proof:** the new DB test and the new Playwright test, plus
  `make verify-full`.
- **Rewritten ask:** Let the three add endpoints take an optional `tags` list,
  validate it with the channel rules, and render a Tags field in both add
  surfaces that names the default a blank field would use.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Backend: `tags` on the three add models, passed to the services; the
   services normalize and replace the seed.
2. OpenAPI and the generated client regenerated.
3. `parseTags` and `seedTagFor` in the paper's source helpers, with unit tests.
4. The two add surfaces take the field, and the action sends it only when
   filled.
5. Prove it at the API and at the form.

## Progress
- 2026-11-02: Backend and both surfaces built; `tags` omitted or empty keeps
  the seed (TASK-DK0118). The reader's names replace the seed, except the
  paper's `substack` marker.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/api/v1/sources.py`, `backend/app/services/sources.py`
- `openapi.json`, `frontend/src/lib/api/generated/client.ts`
- `frontend/src/lib/paper/sources.ts` (`parseTags`, `seedTagFor`)
- `frontend/src/lib/server/sourceActions.ts`
- `frontend/src/lib/paper/SourceManager.svelte`
- `frontend/src/lib/settings/SourceSetupCard.svelte`

## Claims
- A tag typed while adding is the tag the source carries, and a blank field
  leaves the seeded default untouched (`test_tags_given_while_adding_replace_the_default`).
- The field names the default before saving, for both a link and a handle
  (`add-menu.e2e.ts`, "a tag typed with the link names the channel").

## Blockers
None.

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification
- `make verify-full` on this revision: ruff, Pyrefly, import-linter, 999 fast
  pytest (+6 skipped), 426 slow pytest, svelte-check 0/0, and Playwright
  412/412.
- Read as: `make verify-full` reported one pre-existing timing flake
  (`home/delivery.e2e.ts` "unfolds at 4.7 seconds", a `page.clock` test), which
  passes on its own (16/16) and in the full rerun (412/412). No home code was
  touched.

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
