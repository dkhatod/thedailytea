---
id: TASK-DK0023
title: "Reader slice R2: the settings follow the reader"
owner: "Dhruv Khatod"
branch: "feat/reader-shell"
base: "25491171b14b835b16c838423373095ff79d57f6"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0022"]        # e.g. ["TASK-041"]
created: "2026-10-18"
updated: "2026-10-31"
---

## Goal

A reader's settings belong to the reader, not to one browser. `reader_prefs` is
one row per user, closed sets are CHECK constraints, `GET` answers with defaults
when nothing is saved and creates no row, `PUT` replaces, and no request can name
another reader's settings. The edition route loads the record alongside the
edition and the reader saves through a route action, so "Make this my default"
survives a new device. The schema doc, OpenAPI and the generated client are
regenerated.

## Non-goals

- No read state (`item_reads`) and no highlights (`item_highlights`): those are
  R3 and R4, specified in ADR-0014 and not built here.
- No conflict resolution between devices. Five fields are last-write-wins.
- No settings UI beyond what R1 shipped: the toolbar writes the same record.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** make reading settings safe to lose. A settings read that
  fails must not cost a reader their paper, so the loader answers null and the
  reader keeps its device defaults; the save path tells the reader which of the
  two copies is authoritative. Also keep the API's closed sets in one place
  (`Literal` at the edge, CHECK in the database) so no other path can store a
  value the reader cannot render.
- **Raw material:** `docs/reader-rebuild-design.md` (Persistence and accessibility boundaries), `docs/adr/0014-reader-state.md`,
  `backend/app/repositories/profiles.py` (the scoping pattern),
  `backend/app/repositories/base.py` (user_id is constructed, not optional),
  `backend/tests/test_edition_api.py` (session-cookie fixture the routes need),
  and `frontend/src/lib/reader/settings.ts` (the record both sides share).
- **Method and tools:** test-first in pytest against the real database
  (`backend/tests/test_reader_prefs.py`, written red first: 404, then the route
  existing); Vitest for the wire mapping; Alembic migration with `_guards`;
  `scripts/gen_schema_doc.py` against the local database; `make docs-openapi`.
- **Independent proof:** 12 pytest cases including one reader's settings not
  being another's and reading defaults creating no row; 66 Vitest cases
  including the API-shape round trip; `make verify-fast`; regenerated
  `docs/schema.md` and OpenAPI, which CI diffs.
- **Rewritten ask:** put the reader's five settings in the user's own database,
  read them with the edition, save them from the toolbar, and prove the scoping
  and the closed sets.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `backend/tests/test_reader_prefs.py` first (red), then migration 0008,
   `ReaderPrefsRepository`, `ReaderPrefsPayload`, the `/v1/reader` routes.
2. Move `require_user` into `app/api/deps.py` so every authenticated router
   shares one definition of who is asking.
3. `frontend/src/lib/server/reader.ts` + the route's parallel load and
   `savePrefs` action; the reader takes the saved record and reports the save.
4. Regenerate `docs/schema.md`, `openapi.json` and the generated client.
5. `make verify-fast`.

## Progress
- 2026-10-18: written red first. Two of my own mistakes were caught by the
  harness before the code: `make_user` takes keyword arguments, and a long line.
  Then the real red: `GET /v1/reader/prefs` was 404.
- 2026-10-18: migration 0008 applied to the local test database only (the shared
  cloud database drifts from the migrations, which cost a session earlier). The
  route lives at `/v1/reader/prefs`; `require_user` moved to `app/api/deps.py`.
- 2026-10-18: import-linter refused the first shape (routes importing a
  repository) and was right. The value type moved to `app/core/reader_prefs.py`,
  the repository and schema read it from there, and `app/services/reader.py` is
  the only door the route uses. The rename also fixed a real import-resolution
  collision: four modules were called `reader.py`.
- 2026-10-18: pyrefly caught a bug the tests could not — the route handlers were
  named `read_prefs`/`save_prefs`, shadowing the services they call, so the call
  would have recursed into the handler. The service module is imported and
  called by name now.
- 2026-10-18: the SQL lint rule `no-python-sql-string-concat` flags adjacent
  string literals inside `text(...)`. The statements are module constants now,
  one literal each, still fully parameterised.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Claims
- One row per user, replaced not duplicated: `test_saving_twice_replaces_rather_than_duplicates`
  asserts one row and the last value.
- Another reader's settings are unreachable: the scope is the session, and
  `test_one_readers_settings_are_not_anothers` proves a second reader still sees
  defaults after the first saved.
- Reading defaults writes nothing: the table is empty after a `GET`.
- Closed sets enforced twice: `Literal` at the edge (7 parametrised 422 cases)
  and CHECK constraints in the database.
- 12 pytest cases pass against the local database; 66 Vitest cases pass;
  `svelte-check` 0 errors.
- The layering is enforced, not assumed: import-linter reports 5 kept / 0
  broken, `pyrefly check .` reports 0 errors, and `make verify-fast` exits 0
  (454 pytest, svelte-check 0 errors).
- NOT claimed: a browser round-trip of save-then-reload across devices. That
  needs the API and a real session running; the route is covered by pytest and
  the wiring by `svelte-check` and the mapping tests.

## Artifacts
- `backend/migrations/versions/20261020_0900_0008_reader_prefs.py`
- `backend/app/repositories/reader.py`, `backend/app/schemas/reader.py`,
  `backend/app/api/v1/reader.py`
- `backend/tests/test_reader_prefs.py`
- `frontend/src/lib/server/reader.ts`, the route's load and action,
  `frontend/src/lib/reader/settings.ts` (wire mapping)
- `docs/schema.md`, `openapi.json`, `frontend/src/lib/api/generated/client.ts`
- `docs/adr/0014-reader-state.md`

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
- **Current state:** READY_FOR_REVIEW
- **Next action:** slice R3, the article reader with highlights and notes.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
