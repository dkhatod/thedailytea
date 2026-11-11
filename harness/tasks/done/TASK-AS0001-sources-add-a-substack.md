---
id: TASK-AS0001
title: "sources: add a Substack + generate-now UI and ingest"
owner: "achang252024S"
branch: "feat/substack-source-generate-now"
base: "615905bfe8c0a70127d48c78a095770d1fe5c0dd"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0003"]        # merged to main as PR #28
created: "2026-10-13"
updated: "2026-10-13"
---

## Goal

User stories:

- *As a user, I want to add a Substack creator, so their posts appear in my
  paper.* Done = `POST /v1/sources/substack` turns a handle or URL into an
  `rss` source linked to the user's paper, and the real RSS plugin ingests its
  posts into the pool through the shared fetch layer.
- *As a user, I want to trigger generation manually, so I get an immediate
  paper.* Done = `/home` has a "Generate my paper" button wired to DK0003's
  `POST /v1/profiles/{id}/editions` + `GET /v1/jobs/{id}`, and
  `refresh_profile_sources` exists for DK0003's compose job to call so the
  edition includes fresh posts.

## Non-goals

- Compose service, job queue, rankers, edition/job API (TASK-DK0003).
- Rendering an edition (reading story, #18).
- Onboarding / presets (`GET /v1/profiles/default` is a marked stand-in).
- Scheduler lead-time ingest; conditional GET (needs an SDK change).

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Pure rules: Substack normalizer, canonical URL v1, config hash.
2. Shared fetch layer (timeouts, decoded-size cap, SSRF guard per hop).
3. Real RSS/Atom plugin + config schema.
4. Repositories (profiles, sources, pool writes), ingest + refresh services.
5. API: `POST /v1/sources/substack`, `GET /v1/profiles/default`,
   `GET /v1/profiles/{id}/sources`; shared `current_user` dependency.
6. `/home` UI: add Substack, sources list, generate + poll, latest edition.
7. OpenAPI + TS client regenerated; ADR-0009; user-flows §2a.

## Progress
- 2026-10-13: Scope split agreed with the user: DK0003 owns compose/jobs/
  edition API; this task owns sources, fetch, ingest and the /home controls.
  Integration seam: DK0003's compose handler calls
  `app.services.refresh.refresh_profile_sources(...)` for `trigger="manual"`.
- 2026-10-13: Worker fixes found on the way: plugin dir was `parents[3]`
  (one level too high), `os.uname()` crashes on Windows, and the backend image
  never copied `plugins/`.
- 2026-10-13: Slow suite on Windows: 144 failures, all `psycopg cannot use
  the 'ProactorEventLoop'` — pre-existing for every DB test on Windows, not
  this change. Fixed with `app.db.event_loop_factory()` (selector loop on
  win32, `None` elsewhere), used by a Windows-only
  `pytest_asyncio_loop_factories` hook in conftest and by the worker's
  `asyncio.run` calls. CI/macOS behaviour unchanged.
- 2026-10-13: Two more fixes from the first full run: `test_readyz` uses
  Starlette's sync TestClient (own loop) — now passes the loop factory; and
  `_feed` in test_substack_db dated posts by position, so adding a post
  re-dated the others (a real content change) — posts now have fixed dates.
  Windows tip: use `127.0.0.1`, not `localhost`, in `.env` — `localhost`
  tries IPv6 first and each connect waited ~30 s for Docker Desktop.
- 2026-10-13: Fast gate green; slow suite not run locally (no Postgres on the
  dev machine). Live fetch of a real Substack feed through the plugin: 20 valid
  items.

- 2026-10-13: TASK-DK0003 merged to main (PR #28). Merged main into this
  branch: kept both routers in `app/main.py`; regenerated `openapi.json` and
  the TS client. Integration fixes in `app/worker.py`: read the jsonb job
  payload as a dict (`_job_profile_id`; was `json.loads` → every job
  `bad_payload`); `work_tick` calls `refresh_profile_sources` before
  composing; `work_tick_blocking` uses `db.event_loop_factory()`. Default
  paper now has a valid schedule (weekdays 07:00, user's timezone) — the
  empty `days` list was logged as malformed and dated editions in UTC.
  New tests: `test_generate_now_db.py` (whole path through `work_tick`;
  mutation-checked: reintroducing the payload bug fails it),
  `test_worker_payload.py`, `test_default_paper.py`. Shared feed helpers moved
  to `tests/feeds.py`, fixtures to `conftest.py`. Live check with the real
  worker process and astralcodexten: job succeeded in ~10 s, edition No. 1
  with 5 items, no warnings.

## Recall
### plugins: no rules
### fetch: no rules
### sources: no rules
### ingestion: no rules
### api: no rules
### frontend: no rules

## Artifacts
- ADR: docs/adr/0009-substack-sources-ingest-and-refresh.md
- PR: <to be opened by the owner>

## Claims
- kind: command_ran
  command: ruff check . && pyrefly check . && lint-imports
  result: pass
- kind: command_ran
  command: pytest backend/tests -q   (full suite, local Docker Postgres at head 0005)
  result: pass (525 passed, 6 skipped)
- kind: command_ran
  command: npm run check && vitest --run
  result: pass (0 errors; 18 tests)
- kind: criterion_met
  criterion: add a Substack → generate now → its posts appear in the edition
  evidence: backend/tests/test_generate_now_db.py; live run with the real worker
- kind: file_exists
  path: backend/app/services/refresh.py

## Blockers
- none. Manual click-through on /home with the worker running is the last check.

## Terminal Status
- **Current state:** main (incl. DK0003) merged in; both stories work end to end.
- **Next action:** owner commits the merge, pushes, click-through on /home, READY_FOR_REVIEW.
- **PR:** feat/substack-source-generate-now
- **Merge commit:**

## Verification

``` bash
make verify-fast
uv run pytest backend/tests/test_substack_db.py -q
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
