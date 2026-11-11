---
id: TASK-C0003
title: "Source manager: add, check, fetch now and remove sources (issues 12 and 13)"
owner: "CBSimmons5"
branch: "source-manager"
base: "b80bc33ef345d6885f9d25f6ac6fa6f39e77d43a"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-30"
updated: "2026-10-30"
---

## Goal

A signed-in user can manage their paper's sources from the Sources page: add one
(from a starter card or a pasted link, with the platform picked from the link),
see each source's status and last successful fetch, fetch one now, and remove
one. A link nothing can read is refused when it is added, with a plain reason, so
it is never kept as a source that can only fail. Setup opens on the default paper
with its starters already followed, using the same component.

## Non-goals

- Partial editions that show an "unavailable" slot with a reason, and backoff for
  repeated failures (issue 5). The status wording here is consistent with them.
- Plugins for YouTube and Spotify. They appear as "Coming soon"; a link to them
  is refused with "No plugin found".
- Following a single post. A Substack post link follows the whole publication.
- The plugin browser (README per source, per-source layout choices).

## Definition
- **Beyond the ask:** the check on add runs through the worker, not the API
  (ADR-0009: the API never fetches), and it skips what cannot or need not be
  checked: catalog cards (known good), sites that never serve feeds (refused at
  once, no fetch), an unchanged follow, and a missing worker (no point waiting).
  A feed that reads but yields no full article is refused too, because the paper
  prints whole articles only (ADR-0010). Found and fixed on the way: the worker
  polled for jobs every 15 seconds, which made every check and Fetch now wait.
- **Raw material:** `docs/adr/0009` (API never fetches), `docs/adr/0010`
  (full-text only), `docs/adr/0023` (setup), `docs/plugins.md` section 6 (health,
  typed errors), issues 11, 12, 13 and 5, the team's slides on source plugins,
  and real feeds fetched through the live worker.
- **Method and tools:** SQL kept in repositories, services call the worker through
  the job queue; Postgres tests that run the real API, queue and `work_tick` with
  only the network faked; Vitest render tests; Playwright against the fake API;
  checked by hand in a browser at desktop and phone width against the live stack.
- **Independent proof:** `make verify-fast`, the slow Postgres suite, Vitest, the
  full Playwright suite, the OpenAPI drift check, and timed runs of real links
  (Facebook refused in milliseconds, a real feed accepted in about a second).
- **Rewritten ask:** build the source manager so adding, checking, fetching and
  removing a source behave as above, quickly, and in the app's own style.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Backend: fetch one source now, remove (soft delete), follow any feed link,
   last_success_at, tags, last_run_items.
2. Backend: check a new link with a first fetch through the worker; refuse sites
   that cannot work without fetching; refuse feeds with no full articles.
3. Setup prepares the default paper with its starters; shared component.
4. Frontend: Sources page on the newsstand surface, a container per platform, a
   platform-first add menu, plain-language refusals.
5. Verify end to end, then PR.

## Progress
- 2026-10-30: built and verified against the live stack. Merged main (home became
  the newsstand, source management moved to /sources) and ported onto it.

## Recall
### 2026-10-30T17:40:22+00:00 api: none
### 2026-10-30T17:40:22+00:00 schema: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- ADR-0023 amendment: setup prepares the paper when it opens.
- `docs/onboarding.md` and `docs/auth-and-api.md` updated.
- New: `backend/app/core/sources/feed.py`, `backend/tests/test_source_manager_db.py`,
  `backend/tests/test_source_check_db.py`, `frontend/src/lib/paper/SourceManager.svelte`,
  `frontend/src/lib/paper/sources.ts`, `frontend/src/lib/server/sourceActions.ts`.
- PR: filled in by `task done`.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/tests/test_source_check_db.py
- kind: criterion_met
  criterion: A link nothing can read is refused when it is added, with a plain reason
  evidence: backend/tests/test_source_check_db.py (web page, unreachable site, headline-only feed)
- kind: criterion_met
  criterion: A source can be fetched now and removed without changing past editions
  evidence: backend/tests/test_source_manager_db.py

## Blockers
- none

## Terminal Status
- **Current state:** built; backend 1023 passed (6 skipped as before), Vitest 674,
  Playwright 219 of 220 (the one failure is an upstream timing test that passes
  on rerun: clock.pauseAt cannot fast-forward to the past).
- **Next action:** review.
- **PR:** https://github.com/dkhatod/thedailytea/pull/87
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
