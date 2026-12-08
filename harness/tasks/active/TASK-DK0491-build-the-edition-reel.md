---
id: TASK-DK0491
title: "Build the edition reel across ten real days"
owner: "Dhruv Khatod"
branch: ""
base: "192596f6a36b3416ab5bac3d08bc1038968362bb"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-29"
updated: "2026-11-30"
---

## Goal

Build the approved edition reel: one tracked offline CLI that composes all ten real corpus days with the current engine, shoots an A4 sheet and a phone strip per day, diffs against the previous reel by plan, and shows an HTML index with one owner verdict per day that reaches the taste ledger unchanged. Run it on all ten days at BASE and gate with `--full`.

## Non-goals

No engine optimisation, product schema or API change, editor-visible change, PR, commit, or visual verdict that the owner has not made. No new dependency. No crop logic; the card keeps a placeholder strip only.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** A "real day" means a day id in `corpus/real`, composed with the station's measured-overlay rule; provenance records raw and overlay SHAs. The reel runs against the tree at invocation and records its git SHA. "Offline" means no network during `make reel`: the explicit `reel-warm` target fills the picture cache first. The ruling wins over the design where they differ.
- **Questions asked:** DESIGN asked one fork about no-network rendering and cold runtime; the manager ruled A, a cache-backed two-tier CLI. No new fork at BUILD; if one appears, exit with a QUESTION.
- **Beyond the ask:** Use the film editor's dailies method: first reaction box before any summary, A4 first, change callouts, and per-day timing on every card. Report the measured hot spots as a finding for another lane rather than tuning the engine here.
- **Raw material:** `frontend/scripts/curated-contact-sheet.mjs`, `backend/app/curated/dev/review.py`, `harness-local/corpus/real/*.json`, `harness-local/evidence/taste-ledger/{CODES.json,CAPTURE.md,backfill.json}`, `tools/contact/`, and the accepted DESIGN and RULING-DESIGN in `harness-local/agent-workflow/evidence/edition-reel/`.
- **Method and tools:** TDD: write the five named falsifiers red first. Reuse the station and existing shoot script. Run scoped Python tests, ruff, pyrefly, import-linter and svelte-check; leave the full gate to the harness task with `--full`. Guard unknown runs with `memguard.sh`. Compose one hot day under cProfile and report the top three costs.
- **Independent proof:** Falsifier tests on real bundle mutations; `capture.py --check` accepts the verdict draft; the index HTML opens and shows ten day cards with real PNGs; three cards inspected at native size; the `--full` harness gate passes on the final revision.
- **Rewritten ask:** Build the tracked offline reel from the approved design, run it on all ten real days, put the owner's first reaction and one verdict per day on the index, record timing and plan diffs, prove verdict capture round-trips to the taste ledger, and report cold, warm and no-change timings plus a cProfile finding.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The owner opens one index each morning and judges ten real A4 sheets; a tap plus one line becomes one taste-ledger row bound to the exact sheet seen.
- **Plausible failure:** A diff keyed by page address mislabels moved stories; a verdict writes a code the ledger rejects; a proof shows no target; a cached reel reuses a stale engine or corpus; a network fetch hides inside `make reel`.
- **Falsifier:** Mutate a real 322-item bundle's picture id, reason code and page order and assert the right diff rows; assert `capture.py --check` accepts a valid draft and rejects unknown codes; change each cache binding one at a time; run offline with a blocked network.

## Plan
1. Set up the isolated worktree and task; read the station, shoot path, ledger schema and real corpus at BASE.
2. Write the five falsifiers red; run them to see the expected failures.
3. Implement the narrow CLI modules and the index UI from the approved design; re-run only the falsifiers that were red.
4. Run the reel on ten days; record cold, warm and no-change timings and the cProfile finding; inspect the index and three cards at native size.
5. Fill claims and artifacts, gate the task with `--full`, and hand off.

## Progress
- 2026-11-29: Worktree at BASE 192596f6; approved DESIGN and RULING read; task created. No product file edited yet.
- 2026-11-29: Five falsifiers written red (two collection errors for missing modules); plan diff and verdict draft modules written to green; 8 tests pass.
- 2026-11-29: Full warm tier fetched 29 picture URLs (13.5 MB, 3 s) and composed 10 days in 89.4 s with three workers.
- 2026-11-29: First full shoot produced seven flat-grey A4 sheets; fixed the Svelte transform override and the orphan vite process tree. Re-shot all ten days: 20 sheets, 241 pages, 66 printed pictures, 0 broken, 0 uncached requests.
- 2026-11-29: Fixed a no-change false positive (pixel manifest keyed by day only) and a misleading cold-time summary; final no-change reel has 0 diff rows and reports last cold 87.5 s.
- 2026-11-29: Art director gate recorded in `SELF-REVIEW-BUILD.md`; three A4 sheets and one phone strip opened at native size, index top and one card captured at 100%.
- 2026-11-29: A probe used a symlinked ledger and truncated the shared taste ledger's notes and drafts. Rebuilt drafts from the surviving resolved records; outputs are byte-identical to the saved originals and `capture.py --check` plus five ledger tests pass. Exact note headings remain lost (Blockers).
- 2026-11-29: `task update --full` under memguard 6000/1800 was killed at 1,800 s (peak 1,921 MB) with no gate output. Other lanes' pytest processes were still running. Task remains IN_PROGRESS; the canonical gate is for the manager.

## Recall
### 2026-11-29T22:50:02+00:00 composition: RULE-006
### 2026-11-29T22:50:03+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008
### 2026-11-29T22:50:03+00:00 frontend: RULE-010, RULE-009
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Tracked: `scripts/edition_reel/{reel.py,compose_days.py,plan_diff.py,index.py,verdict_draft.py,verdict_server.py,warm.mjs,shoot.mjs,README.md}`; `scripts/edition_reel/tests/test_{plan_diff,verdict_draft}.py`; `Makefile`; `pyproject.toml` (ruff/pyrefly paths for the tool).
- Reel output (untracked): `harness-local/evidence/edition-reel/latest/` — `index.html`, 20 PNGs, `provenance.json`, `STATE.json`, `diff.jsonl`, `signatures.json`, `shoot-manifest.json`, `shoot-failures.json`.
- Evidence (untracked): `harness-local/agent-workflow/evidence/edition-reel/{SELF-REVIEW-BUILD.md,index-top.png,index-card-quiet.png}`.
- No PR, no commit.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The reel covers all ten real days with real rendered pictures, offline. | `make reel ARGS="--out harness-local/evidence/edition-reel/latest --cache harness-local/cache/edition-reel-pictures --id reel-10days"` + `shoot-manifest.json` + `shoot-failures.json` | 20 sheets, 241 pages, 66 printed pictures, 0 broken, 0 missed, 0 uncached requests; rc 0; wall 21.0 s reused. | Does not prove ink on paper; no remote source was fetched during this run. |
| Plan diff explains decisions, not page numbers or pixels. | `uv run pytest -q scripts/edition_reel/tests` on the real 322-item bundle | 8 passed; picture swap, structured reason change, pagination no-op, first-reel baseline, same-frame pixel boundary, geometry, verdict round-trip, unknown-code rejection. | Mutations are injected by tests; no engine round changed during this lane. |
| A tap and one line become one unchanged-ledger row. | `python3 -m unittest -q test_capture` in the restored ledger + browser POST to `/verdict` on a real-copy ledger | 5 ledger tests OK; browser status `saved reel-reel-10days-quiet-2026-11-10`; probe ledger `capture.py --check` OK with 35 rows. | No owner verdict was recorded; only a synthetic note and one browser tap. |
| An unchanged engine and corpus produce no changes. | Two consecutive `make reel` runs on the same output; `wc -l diff.jsonl`, `provenance.json` | 0 diff rows; `days_reused=10`; `compose_seconds=0.0`; `cold_compose_seconds=87.5`; warm compose 89.4 s. | Reuse is keyed to SHA inputs; a different tree always recomposes. |
| Composition cost is reported, not hidden, and its hot spots are named. | `cProfile` on `live-2026-11-28-repaired` under memguard 2500/300 | 85.6 s day total (edit 9.9, A4 44.3, phone 31.3); top internal time: `re.Pattern.search` 23.3 s, `re.Pattern.findall` 5.9 s, `dataclasses.replace` 3.2 s. | One day, one revision; no engine optimisation was attempted here. |
| Light static and test checks pass on the tracked diff. | `uv run ruff check/format --check scripts/edition_reel`; `uv run pyrefly check scripts/edition_reel`; `uv run pytest -q scripts/edition_reel/tests` | All checks passed; 0 pyrefly errors; 8 tests passed. | Does not exercise the product suites or Playwright. |
| The `--full` harness gate did not complete in this lane. | `memguard.sh 6000 1800 uv run harness/bin/harness.py task update TASK-DK0491 --status READY_FOR_REVIEW --full` | rc 124, killed after 1,800 s, peak 1,921 MB; task stayed IN_PROGRESS; other lanes' pytest processes were observed. | No command result from `verify-full` is claimed; no product failure was isolated. |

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
- Full gate timeout: `verify-full` did not finish inside the machine guard while other lanes tested; the manager must run the canonical gate on the final revision. No product failure was observed, but none is proved either.
- Shared taste-ledger incident: a symlinked probe directory truncated `owner-notes/2026-11-29.md` and deleted the original input drafts. Drafts were rebuilt from the 34 surviving resolved records; `ledger.jsonl` and `coverage-report.json` are byte-identical to the saved originals, `capture.py --check` and all five tests pass. The quoted clauses survive in source order, but the original note headings and human draft wording do not. The owner's copy of that notes file is needed if exact headings matter.

## Terminal Status
- **Current state:** BUILD complete; art director gate recorded; `--full` gate timed out at 1,800 s and the task remains IN_PROGRESS.
- **Next action:** manager runs the canonical full gate when other lanes close, reviews the reel index and the ledger incident, then decides whether to accept the rebuilt notes.
- **PR:** none (delegate does not open one).
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```
