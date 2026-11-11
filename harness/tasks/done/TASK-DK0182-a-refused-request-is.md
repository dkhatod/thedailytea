---
id: TASK-DK0182
title: "a refused request is not unreachable"
owner: "Dhruv Khatod"
branch: ""
base: "59ca34f2b159d659aa16df3ec489a84457f93866"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-08"
updated: "2026-11-11"
---

## Goal

A host that answers with an error status is a distinct event from a host we
cannot reach, and it says so. `TypedFailure` gains a ninth kind, `refused`:
the host answered, and refused the request. The source card prints one concise
line that carries the evidence we already store (the status code) and makes no
promise that retrying will help.

Done means: a 400 from a feed URL records `refused`, the sources page reads
"Refused our request (http 400). Nothing on your side will fix it.", and a
mapping test fails if any status class drifts back into `unreachable`.

## Non-goals

- No change to retry behaviour. Every enabled source is still refetched each
  edition, whatever the kind.
- No change to the backoff or `health` thresholds (`record_outcome`).
- No new column. `source_runs.error_detail` already exists and is written;
  this task reads it instead of adding storage.
- No rework of the composer's "unavailable" slot reason.

## Definition
- **Assumptions and readings:** Reading: a 400 from the feed is a host that answered and refused us, not a host we could not reach, and the card should say which. Interpretations seen: (a) reword `unreachable`, (b) add a ninth kind. Chose (b) so the old word keeps one meaning (the network) and the new evidence has a home. Second reading: the Substack archive lookup is not redundant (slow Boring's bodies overlap in length between paid and free), so the fix is its blast radius, not its existence.
- **Questions asked:** Three, answered by the owner: when the archive is unreadable, print the feed as it came (do not fail the source); the note should be concise and carry the status; make no retry promise. The owner also chose to fold the Substack probe into this task.
- **Beyond the ask:** Three moves the requester did not name. (1) The
  add-a-source message lies the same way — a 429 or a refusal tells the person
  "We could not reach that address" — so `_CHECK_CODES` learns `refused` too.
  (2) `error_detail` is written to every failed run and read by nobody; surfacing
  it turns the next incident from a diagnosis into a glance. (3) The
  status-to-kind mapping becomes a table with a test per status class, so the
  next drift fails in CI instead of in five live sources.
- **Raw material:** `docs/plugins.md` §6 (the closed set);
  `backend/app/plugins/sdk.py` `_FAILURE_KINDS`; `feedparse.http_failure`;
  `repositories/pool.py:finish_run` (writes `error_detail`);
  `repositories/sources.py:list_for_profile` (drops it); the live evidence from
  2026-11-07: `archive?sort=new&offset=0&limit=50` → 400 `{"param":"offset"}`
  on five sources that answered instantly.
- **Method and tools:** TDD. Write the mapping table test first (400/405/410/418
  → refused, 500/502/503 → unreachable, 401/403/404/429 unchanged), then the
  kind, then the plumbing, then the sentence. Chrome DevTools for the live
  check on the sources page. `make verify-fast`, then `make verify-full` for the
  e2e and OpenAPI drift.
- **Independent proof:** `backend/tests/test_plugin_rss.py`'s mapping test and
  `frontend/src/lib/paper/sources.test.ts`'s note test both fail if the mapping
  or the sentence regresses. Live proof: the sources page for the account in the
  session, and the OpenAPI drift check for the new `last_run_error_detail`.
- **Rewritten ask:** Rename the failure, do not reword it. Add `refused` to the
  closed set with an ADR, map unclassified 4xx to it, carry the stored detail
  into the note, and promise nothing about retrying.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. ADR-0061: the ninth kind, why a 4xx is not unreachable, and what it costs
   (a closed-set change, SDK 1.4.0 additive). Update `docs/plugins.md` §6.
2. SDK: `refused` in `FailureKind` and `_FAILURE_KINDS`; SDK_VERSION 1.4.0.
3. `feedparse.http_failure`: a mapping table — 401/403 auth, 404 not_found,
   429 rate_limited, other 4xx refused, 5xx unreachable. Test per class.
4. Read the detail: `list_for_profile` selects `r.error_detail`, `LinkedSource`
   carries `last_run_error_detail`, the API exposes it, regenerate the TS
   client (auto tier).
5. `_CHECK_CODES`: `refused` gets its own code and message.
6. Frontend: `ERRORS.refused`, and `errorNote` appends the stored status in
   parentheses when the kind is `refused`; no retry sentence.
7. Live check on the sources page, then gates.

## Progress
- 2026-11-08: Reproduced the live row before changing anything: the account's
  `Velvet Noise` run at 00:24:55Z recorded `unreachable` with
  `error_detail = "http 400"` in 531 ms. The evidence was already stored; the
  card composed its sentence from the kind alone. The long-running dev worker
  started at 18:10 local, before `59ca34f` (19:09), so it was also running the
  old `offset=0&limit=50` archive request. Two defects, one screen.
- 2026-11-08: Proved the feed cannot classify paid posts. Slow Boring ships
  `content:encoded` of 5552, 4927 and 9600 chars for `only_paid` posts and 5764
  for a free one; lengths overlap, so the archive request is not redundant.
  What was wrong was its blast radius, not its existence.
- 2026-11-08: Chose the ninth kind over rewording `unreachable`, and the
  blacklist invariant over fail-closed, after asking the owner about the
  fallback (print the feed as it came), the sentence (concise, with the status)
  and the retry promise (none, keep retrying). Folded the Substack probe into
  this task per the owner's choice.
- 2026-11-08: Found `source_runs.error_detail` was already written by
  `finish_run` and read by nobody; no column was needed.
- 2026-11-08: Found `ctx.log` was wired to `_no_log` in production, so a plugin
  note was unreachable. `run_ingest` now passes `_plugin_log`.
- 2026-11-08: Unblocked a pre-existing red test (stale `Back to what prints`
  assertion on `FillFact`, left by `02ea216`; the way back lives on the proof's
  own note). Dropped the dead `onback` prop it guarded.

## Recall
### 2026-11-08T00:21:29+00:00 plugins: INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- ADR: `docs/adr/0061-a-refused-request-is-not-unreachable.md` (proposed)
- `docs/plugins.md` §6 rewritten: the kind says whose problem it is, plus the
  advisory-lookup rule
- SDK 1.4.0: `refused` in `FailureKind` / `_FAILURE_KINDS`
- `openapi.json` + `frontend/src/lib/api/generated/client.ts`: `last_run_error_detail`
- Screenshot of the live sentence: `/tmp/refused-live.png` (headless Chrome on
  the dev stack, 2026-11-07 19:31 local)
- <PR URL, migration files, ADR links>

## Claims
- kind: criterion_met
  criterion: a 400 from a feed URL records `refused`
  evidence: >-
    Live, against the real host: the plugin was handed the exact request the old
    worker made — velvetnoise.substack.com/api/v1/archive?sort=new&offset=0&limit=50
    — and returned TypedFailure(kind='refused', detail='http 400'). The same
    plugin on .../feed returned 20 items.
- kind: criterion_met
  criterion: the sources page reads "Refused our request (http 400). Nothing on
    your side will fix it."
  evidence: >-
    Rendered in the browser on the dev stack (headless Chrome, logged in as
    asdvasdvnkdsvnksdnv). Velvet Noise was pointed at the failing URL, "Fetch
    now" was pressed, and the card read: "Last error (November 7, 2026 at 7:31
    PM): Refused our request (http 400). Nothing on your side will fix it." It
    kept the 7:30 PM success and showed RETRYING. Screenshot /tmp/refused-live.png.
    The URL was restored and the next fetch answered OK (7:32 PM).
- kind: criterion_met
  criterion: Substack sources no longer fail on an unreadable archive
  evidence: >-
    After restarting the worker, all six sources on the same account answered OK
    (Blackbird Spyplane 7:30 PM, Doomberg 7:31 PM with "No full articles in this
    feed", Platformer, Switched On Pop, The Ankler, Velvet Noise). Every
    "Could not be reached" line is gone. Before the fix the same account had five
    failed sources with error_detail "http 400".
- kind: command_ran
  command: make verify-full
  result: pass (exit 0; 1233 backend + 486 slow + 1196 vitest + 477 playwright)
- kind: command_ran
  command: make verify-docs
  result: pass (exit 0; seam gate passed, scrub clean, 102 harness tests)
- kind: file_exists
  path: docs/adr/0061-a-refused-request-is-not-unreachable.md
- kind: file_exists
  path: plugins/substack/substack/__init__.py

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW
- **Next action:** Accept ADR-0061 (a human merges a gated ADR), then open a PR
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
