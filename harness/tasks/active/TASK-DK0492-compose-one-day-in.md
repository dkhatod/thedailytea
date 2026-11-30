---
id: TASK-DK0492
title: "Compose one day in under ten seconds"
owner: "Dhruv Khatod"
branch: "lane/perf"
base: "eeafff28e2809e12c314311831cd6c8d40127ff5"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

Compose the real day `live-2026-11-28-repaired` in under 10 s on this laptop. Keep every plan byte-identical to BASE 192596f6: the edition reel's `diff.jsonl` has 0 rows on all 10 days.

## Non-goals

No J5 interface, schema, style, setting, dependency or reader-visible change. No F3 unless F1 and F2 leave the day above 10 s.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** `eeafff28` is the base; one compose call holds one style, facts map, cut table and frame. Candidate.identity() names the printed paper; the call-scoped cache also keys every other input `_compose_at` reads. A version_id names an immutable item row, and facts are built from that row.
- **Questions asked:** KICKOFF asked four questions. The manager ruled: keep `eeafff28`; this lane creates the harness task; the temporary reel copy is fine and is removed at EVIDENCE; returning the frozen PagePlan is approved. Additions: call-scoped F1 key, proof of version-to-content for F2, third judge on `test_curated_*` timing, 10-day byte identity, 238 to ~10 compositions.
- **Beyond the ask:** A quota check that fails when a distinct composition input is omitted from the cache key, plus before/after timings of the backend fast tests that compose days.
- **Raw material:** cProfile `.prof` and instrument log in `harness-local/agent-workflow/evidence/perf/`; `book.py`, `arrange.py`, `choices.py`, `item_lengths.py`, `contracts/form.py`; `docs/data-model.md` §4 and §8; real day files in the corpus.
- **Method and tools:** Performance engineer's loop: profile, fix the algorithmic cause, re-measure under memguard on a quiet machine, and prove byte identity with real data. Tests first: a composition-count falsifier, a stale-key falsifier and a changed-input miss.
- **Independent proof:** `make reel` diff.jsonl = 0 rows on 10 days; a quiet-machine stopwatch for the named day and the `test_curated_*` subset; focused tests of the two changed modules and their callers.
- **Rewritten ask:** Memoize identical candidate papers inside one compose call, memoize pure form judgements by immutable item version, then prove the target and byte identity with the reel, the count and the test timing.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The reviewer and the owner receive the same page plans and bundle bytes at a lower cost; every compose caller and test run gets cheaper.
- **Plausible failure:** A cache key omits an input that changes a paper; a version_id is reused for different content; a cached plan is mutated by a later caller; a timing run is distorted by another lane's pytest.
- **Falsifier:** Change one key input at a time and assert a miss; assert 238 to ~10 compositions on the real day; assert reel diff.jsonl = 0 rows; time once with `pgrep -fl pytest` empty.

## Plan
1. Write failing tests: call-scoped composition count and changed-input miss; form cache miss on changed content; version-immutability proof in evidence.
2. Add the call-scoped paper cache in `flow/book.py`, then the pure form cache in `contracts/form.py`; keep signatures unchanged.
3. Re-measure the real day, the 10-day reel, the composition count and the `test_curated_*` subset; run static checks on changed files; gate with focused commands and `--skip-verify`.

## Progress
- 2026-11-30: KICKOFF profile and instrument; manager ruled F1 + F2, F3 only if still > 10 s. Task id first minted as DK0491, renamed to DK0492 after finding DK0491 in another lane's worktree.
- 2026-11-30: DESIGN packet written; red tests for both memos failed on BASE (27 paper calls, 2 form judgements for one item, no cache hit); F1 + F2 implemented; focused tests 136 passed; static checks clean.
- 2026-11-30: KICKOFF count disproved. Its spy bound `_compose_at`'s second positional argument (`plan`) as `chosen`, so every identity was `no-identity`. A correct spy on `Candidate` finds 218 attempted calls and 218 distinct `(frame, identity, step)` keys on the real day: F1 has no hits there. F2 cut actual `judge_form` calls from ~37k to 431. Real-day wall under another lane's pytest: 13.4 s (BASE HEAD 31.9 s). Byte identity against clean HEAD eeafff28 holds for the hard day with fixed `PYTHONHASHSEED`; without a fixed seed only set-order in colophon `item_ids` differs.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| <one sentence a reader would recognise> | `<exact command>` or `path/to/artifact.json` -> `<field>` | <the number or the pass count> | <what this does not cover> |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
