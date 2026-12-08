---
id: TASK-DK0469
title: "Make composition deterministic across editions in one process"
owner: "Dhruv Khatod"
branch: ""
base: "78534dfac5e4024be496cd970a88b4aae36093ce"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-23"
updated: "2026-11-23"
---

## Goal

The same edition composes to the same plan whether it runs first or after any other edition in the process. Reproduce the order effect with a script, remove its cause at the source, and prove with a test that composes two days in both orders.

## Non-goals

No re-pinning of recorded hashes without the owner's agreement. No reformatting of other lanes' files, no change to the private corpus, no visual judgement, no commit.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** "Same plan" means an identical serialised page plan (pages, primitives, numbers, reasons), not just the same page count. CleanTrace's 46/18 versus 47/19 refers to `fullstory-2026-11-16`, page and picture-page counts. Fixture editions are `dev.fixture_inputs.fixture_editions()`; real days come from `dev.review._real_days()`. I chose these because they are the exact paths that produced the report.
- **Questions asked:** OakNova was asked (23 Nov): (1) may this lane patch a file Ledger7 owns in the isolated worktree, (2) should a changed pin be re-pinned here, (3) may the open corpus be used if fixtures do not reproduce it. Recommendations: patch in the isolated worktree and flag overlap; do not re-pin; use fixtures first. No answer by the time of writing; the reversible options are assumed.
- **Beyond the ask:** find the class of mutable state, not this one instance: scan the shared caches, module dicts and mutated defaults, and add a regression test that fails on the base revision in both orders.
- **Raw material:** CleanTrace note and its `purity.py`/`one.py` scripts, `AGENTS.md` hard invariant on hidden mutable state, ADR-0088 amendment 10 §1 (one ledger per plan), `dev.review` compose path, `flow.book.compose`, the engine's `@cache` sites.
- **Method and tools:** standalone script in `/tmp/wt-determ` printing ids/hashes/counts only, under `harness-local/agent-workflow/memguard.sh`; hash `PagePlan.model_dump(mode="json")`; bisect by composing candidate editions and inspecting module state; reproduce with `pytest`; light gate (`ruff`, `pyrefly`, `lint-imports`, `check_sizes`) on changed files.
- **Independent proof:** a test that composes day A then B and B then A in one process and compares byte-stable plan digests; run unchanged against base `78534dfa` to show it is red before the fix. A second probe composes each fixture edition before the target day.
- **Rewritten ask:** reproduce the reported order dependence of `fullstory-2026-11-16` from raw compose calls; find and remove the one cause of hidden mutable state; add a two-order regression test that is red at base and green after; report changed pins with their cause and wait for the owner before re-pinning.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** every reader of an edition must get the plan the same inputs decide, whatever composed earlier in the process.
- **Plausible failure:** a shared model cache returns nested mutable containers; one caller's edit changes later plans. That is the failure class named in the brief's suspects and in the existing cache-isolation tests.
- **Falsifier:** mutate one caller's style list, then compose a fixture edition and compare stored plan bytes; run the same probe at base and after the change. Two-day both-order test and fullstory order sweep are the valid cases that must pass.

## Plan
1. Script: compose the target day alone, after the fixture editions, and after each other real day; compare plan digests, page counts and picture-page counts.
2. Bisect the earlier composition and any shared state; fix the cause, not the test order.
3. Add a both-orders guard and a red-at-base cache-isolation test, run the light gate and affected tests, and report pins without re-pinning.

## Progress
- 2026-11-23: repro at base and main HEAD: every ordering gives fullstory 47 pages / 16 drawn with identical plan hash. The 46/18 number is CleanTrace's `only_bylineclose` / `only_datecomma` rule-bisect setting, not composition order; no answer from OakNova to Q1-Q3 yet, so the reversible options in the Definition stand.
- 2026-11-23: cached `load_style()` hands out one Style whose nested lists are mutable; mutation changes a later plan (red at base). Removed that cache layer; style document stays cached. New both-order guard passes.
- 2026-11-23: patch.diff and report written; no pins changed.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/agent-workflow/evidence/determ/patch.diff` (3 files; applies to base 78534dfa).
- `harness-local/agent-workflow/evidence/determ/` probes and test logs; report in `harness-local/inbox/oaknova.md` under `## Determinism — report`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The reported 46/18 vs 47/19 order effect does not reproduce at the task base or main HEAD. | `harness-local/agent-workflow/evidence/determ/probe1.log` and `probe5-main-head.log`: compose fullstory alone, after 8 fixture editions, and after each other real day. | 47 pages / 16 drawn and one plan hash in all 7 orderings at each revision; hashes `da3858f25a03895e` (book) and `95dc7398e599e70c` (service at HEAD). | Does not cover the historical CleanTrace shell's `RULE_*` switches or a state that only appears with a different corpus snapshot. |
| CleanTrace's 46/18 belongs to a temporary rule bisect, not to composition order. | `harness-local/agent-workflow/evidence/cleantrace/rule-sweep-isolation-from-head.txt`, sections `only_bylineclose` and `only_datecomma`. | Both sections print `fullstory-2026-11-16 pages= 46 drawn= 18`; the `all_off` section prints 47/19. | Does not reconstruct the unrepeatable one-off the CleanTrace README mentions; no such effect was seen in 14 order probes here. |
| A caller could change later editions through the style cache; that path is closed. | `pytest -q backend/tests/test_curated_order_independence.py backend/tests/test_curated_cache_isolation.py` at base and after the change (`test-base.log`, `test-after.log`). | Base: 1 failed, 6 passed; the failing plan digests were `83c968…` then `9244cd…`. After: 7 passed. | The mutation is injected by the test; no production caller that edits a style was found. Other shared caches were not changed by this patch. |
| No pinned value moved and the light checks pass. | `test-curated-after.log`, `probe1-after.log`, `uv run ruff check/format --check`, `uv run pyrefly check . --project-excludes …`, `uv run lint-imports`, `uv run python scripts/check_sizes.py`. | 1387 passed, 2 skipped, 11 xfailed; post-fix plan hash identical to base; ruff/pyrefly/import-linter/check_sizes clean. | Full `make verify-full`, frontend checks and OpenAPI/Docker gates were not run in this lane. |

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
- No answer from OakNova to Q1-Q3 (patch in isolated worktree, no re-pin, open corpus only if needed). Reversible defaults used; no work stalled.

## Terminal Status
- **Current state:** patch.diff and report delivered; all named checks run and passing; no pins changed.
- **Next action:** OakNova decides whether to merge the small style-cache fix and the two tests, and whether to amend the brief's premise about 46/18.
- **PR:** none (delegate does not open one).
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```
