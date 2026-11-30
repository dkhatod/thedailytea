---
id: TASK-DK0500
title: "Make a new section arrive as data through FormRoute"
owner: "Dhruv Khatod"
branch: ""
base: "a7eabdbc32f7304c4cca5cc916a5c64ba15ed5d5"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

A new department reaches the engine as data: a plugin mapping, style route and words. The FormRoute seam derives its fact paths, gives routes one judge and a closing page slot, and generates one PageRole contract. The standing extension probe passes with FRICTION 0 on a data-only arrival.

## Non-goals

No Anime migration, no J5 axis or chooser change, no critic term/weight registry (row 16), no rendered visual verdict, no merge.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Base is J5's newer tip a7eabdbc (hang fix, tests only; product interfaces unchanged). "Engine edit" is `split-diff.py` path classification with the probe excluded. The one-time seam is reported separately, never hidden in FRICTION.
- **Questions asked:** Manager ruled D1(a) FRICTION 0 as the gate with net growth ≤ +214 and D2(a) ADR 0088 amendment 23; owner accepted the rule. No new question: base and pinned interfaces match the approved design.
- **Beyond the ask:** Style order seeds the incumbent; matching routes are candidates for J5's one judge, so no second chooser survives in `editor/direction.py`.
- **Raw material:** The reconstructed arrival probe and its 16-row scout table, J5's frozen interfaces, real house styles and the prototype seam diff in `evidence/formroute-seam/probe/runs/`.
- **Method and tools:** TDD red-first against the real probe; focused curated tests under memguard; `split-diff.py` as the outside judge; generated-contract `--check`; `make check-sizes`; `git diff --numstat` for the line ledger.
- **Independent proof:** Probe F1–F6 green at the landing, `DOOR … / FRICTION 0` on the data-only diff, frozen Anime consumer tests unchanged, and an ADR amendment carrying the accepted rule.
- **Rewritten ask:** Land the approved FormRoute seam with derived typed paths, route candidates, style-owned words and one generated PageRole contract, and prove a data-only arrival needs no engine edit.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The next department's arrival data and the composed reader plan; a closing route must print its own words and typed numbers before the colophon.
- **Plausible failure:** A hand-kept list drifts from the typed contract; a route becomes a second chooser; the Python and TS role unions disagree; Anime's frozen words or numeral change.
- **Falsifier:** Reconstructed probe red at base and green at landing; `split-diff.py` FRICTION 0; focused Anime renderer and route tests unchanged; generator `--check`.

## Plan
1. Copy the reconstructed probe and arrival into the worktree; watch all five fail (red) and record the command.
2. Apply the approved seam: typed measures and derived paths, route fields/reasons/candidates, style-owned words and desks, closing pages, generated PageRole contract; remove `decisions[0]` from direction.
3. Add F6/F7 gates and the ADR draft; run focused tests, probe, split-diff, size and line accounting; report EVIDENCE.

## Progress
- 2026-11-30: Task opened from BRIEF-BUILD; base a7eabdbc; built and evidenced.
- 2026-11-30: Renumbered from DK0485 to DK0500 (third collision); capture
  `ea8409be-4070-40f6-8ade-7b9587436134` records the harness numbering failure.

## Recall
<!-- The manager owns harness recall; this lane did not run harness task/recall. -->
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Worktree: `/Users/dkat/Documents/cs/thedailytea-wt/formroute-seam-build`, branch
  `lane/formroute-seam-build`, base `a7eabdbc`, uncommitted.
- ADR: `docs/adr/0088-amendment-23-one-form-route-seam.md` (tracked draft, owner merges).
- Probe and arrival: `harness-local/agent-workflow/evidence/formroute-seam/probe/`.
- Runs: `evidence/formroute-seam/build-runs/{base-red-final,probe-final,split-diff-final,consumers-final,fix-rerun}.txt`.
- Line ledger: `evidence/formroute-seam/build-runs/engine-numstat.txt`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The five arrival falsifiers fail at base and pass on the seam | `memguard.sh 2500 300 uv run --offline pytest -q backend/tests/test_extension_arrival_probe.py` on a base worktree and on the final tree, with `probe/arrival/` applied | base 5 failed (0.06 s, rc 1); final 5 passed (0.64 s, rc 0) | No plugin fetch, PNG, finished time mosaic or judged winner |
| A data-only arrival needs no engine edit | `python3 evidence/extension-scout/split-diff.py <worktree>` with seam files hidden | `DOOR 442 lines / FRICTION 0 lines (probe excluded)` | Only the five reconstructed falsifiers; hiding the seam is an accounting device, reported with its cost |
| Focused consumers, including the frozen Anime route, still pass | `memguard.sh 2500 300 uv run --offline pytest -q` over 11 changed-module/consumer files | 97 passed, 8 skipped, 1 failed; after the reason fix the failing ID passed; 11 passed, 4 skipped in two extra consumer files | Private-corpus rows skipped; no whole gate, browser or render run |
| Generated PageRole contract has one authority | `uv run python scripts/gen_page_roles.py --check` | rc 0, `page roles in sync` | No browser check of the `closing` role paint |
| Static checks on touched files pass | `uv run pyrefly check <touched .py>`, `uv run ruff check <touched .py>`, `uv run python scripts/check_sizes.py` | 0 errors; all checks passed; 938 files, 9 over ceiling, 433 budgets, 0 problems | Whole-project pyrefly and `make verify-fast` not run by this lane |
| The two `editor/desks.py` pyrefly errors were NOT pre-existing | `uv run pyrefly check backend/app/curated/editor/desks.py` at base worktree `a7eabdbc` and on this tree before/after the fix | base 0 errors; seam 2 errors; after `stated is not None` guard 0 errors | The handoff's "pre-existing at base" claim is false; no other module was checked |
| One-time engine line growth exceeds the +214 gate | `git diff --numstat` over 18 engine files plus untracked line counts | 327 added / 72 removed, net **+255** (41 over the gate); prototype was 266/52 = +214 | No CSS/JSON data or tests counted; cross-lane LEDGER deletions deliberately not counted |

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
- Line-growth gate missed by 41 lines (+255 vs +214). BUILD-added route-reason and
  seeding code, a shared test helper and a formatted closing-page module account for the
  delta; no readability-for-lines trade was made. Manager decides whether to accept the
  measured cost or order a separate deletion seam.
- A full-suite pytest from the J5 lane was running during the focused runs; no heavy
  probe was run alongside it. Focused runs took under 4 s each and did not need the
  heavy lock.

## Terminal Status
- **Current state:** Build complete; branch uncommitted; task IN_PROGRESS.
- **Next action:** Manager reviews EVIDENCE, rules on the +255 line gate, then gates the
  task and hands the branch to Anime migration BUILD.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
