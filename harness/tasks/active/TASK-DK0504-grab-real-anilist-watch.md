---
id: TASK-DK0504
title: "Grab real AniList watch days and show fired routes"
owner: "Dhruv Khatod"
branch: ""
base: "6306a37138337cbb188ad1b9957dcc7e6331ecb3"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

New corpus bundles carry a real AniList `now`-fixed grab for every reel day. The reel states each day's fired routes, recipes and structured reasons, or the refusal. Scenario days recombine real items. Done means anime.grid fires on at least three grab days, or the exact blocker is printed.

## Non-goals

No daily pipeline, taste loop, product settings, fake item text, rewrite of existing corpus bundles, or full gate. No other lane's worktree or port.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** "Reel day" means a `corpus/real/*.json` stem. "Morning, reader zone" means 08:00 America/New_York, the zone in the source config. Grab means the real plugin's fetch with a fixed `ctx.now()`, no invented text.
- **Questions asked:** One material fork at KICKOFF: the adapter drops `shape=programme` when no episode number exists, so the grab alone cannot fire anime.grid. Options and recommendation are in the KICKOFF exit. No answer yet.
- **Beyond the ask:** Make each day's route decision inspectable from the reel's own output, not from a hand-written route table; keep the witness usable for the next engine port.
- **Raw material:** `plugins/anilist/anilist/__init__.py:461,505`, `forms.json` route `anime.grid`, `backend/app/curated/facts/adapters/anilist.py:60-75`, four corpus days with `payload.next`, `scripts/edition_reel/`, and `harness-local/corpus/INVENTORY.md`.
- **Method and tools:** Smallest falsifier first; real plugin fetch with a fixed clock under the heavy lock; focused tests for touched modules; ruff, format check and pyrefly on changed files. Ports 4190/4183, two workers.
- **Independent proof:** The reel's per-frame route table and A4 plus phone contact sheets; focused tests; a negative case that names the refusal when no route fires.
- **Rewritten ask:** Capture real AniList days with the current plugin at each corpus date; show every route and reason the engine emitted; add real-item scenarios; prove anime.grid fires on at least three days or print the exact blocker.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The owner reading the reel, and the next engine port that needs days containing its material.
- **Plausible failure:** New bundles carry `next[]` yet the engine still classes them as `story`, so the route table shows a refusal while the data looks correct.
- **Falsifier:** `build_facts` on the saved `Coming up on your list` payload: declared `programme`, two entries, resulting `shape=story`. A valid case must yield `shape=programme` with entries present.

## Plan
1. Resolve the adapter/contract fork at KICKOFF; rebase onto lane/integration 7894e177.
2. Write failing tests for the grab and route witness on real corpus data.
3. Grab new bundles, add scenario days, and run the reel under the heavy lock.

## Progress
- 2026-11-30: Read brief, protocol and raw corpus. Confirmed the manager's correction and found a third cause: `build_facts` drops `programme` when `episode is None`. Branch created at 6306a371; manager reports tip 7894e177.
- 2026-11-30: Rebased onto 7894e177. Owner ruled option 1; ADR-0097 decisions 4 and 22 already state the declared shape is honoured, so no new ADR for the adapter. Red test failed (`story` vs `programme`); control hash passed. Adapter guard added; 12 focused tests, ruff, format and pyrefly pass.
- 2026-11-30: Owner changed the target to aired release batches. Wrote `evidence/real-days/DESIGN-BATCH.md` and exited for a ruling.
- 2026-11-30: Ruling approved with changes; committed adapter fix as `93a03e8d`. Found that a new `release_batches` key in `rules.json` is rejected by `Style` (`extra="forbid"`) and editor cannot import the style loader. Exited with one question before batch edits.
- 2026-11-30: Style-home ruling applied; batch contract, editor grouping and ADR-25 draft committed. Grab ran with one past-window probe (4 rows) then 17 unique requests for 10 days; 33 items added per day, one stated `not_found` refusal (`josh`).
- 2026-11-30: Corpus rule moved generated files to `corpus/grab/` and `corpus/scenarios/`; inventory regenerated. Reel rendered 18 explicit days; anime.grid fired on five grab days and one scenario. Rebase onto 42ea7bbb resolved Style/rules conflicts; focused tests and static checks pass on the final revision.

## Recall
### 2026-11-30T02:00:23+00:00 composition: RULE-006
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Worktree `/Users/dkat/Documents/cs/thedailytea-wt/real-days`, branch `lane/real-days`, rebased onto 42ea7bbb; commits `9806e587`, `f47fc1ad`, `441ccc05`, `89c76a78`, `0cf6fc43`.
- Code: AniList adapter + test, `contracts/release_batches.py`, `contracts/facts.py`, `style.py`, `editor/batches.py`, `editor/form_direction.py`, rules/words, ADR-25 draft, reel route witness and scenario/grab scripts.
- Generated data: `harness-local/corpus/grab/*-watching-grab.json` (10), `harness-local/corpus/scenarios/scenario-*.json` (8), `INVENTORY.md`.
- Evidence: `evidence/real-days/ROUTES-FIRED.md`, `SELF-REVIEW.md`, `reel-run.log`; sheets in `harness-local/review/shots/real-days/`; reel output in `harness-local/evidence/edition-reel/real-days/`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Four corpus days carry `payload.next`, but the facts adapter dropped `programme` | `uv run python` on `watching-2026-11-28.json` through `build_facts` (base) | declared `programme`, 2 entries, `shape=story` | Other payload variants and the full engine run |
| The declared shape survives with entries | `uv run pytest -q -p no:randomly backend/tests/test_curated_anilist_facts.py backend/tests/test_curated_release_batches.py` | 19 passed in 0.63 s on the final rebased tree | Real plugin fetches and the full gate |
| A single episode item keeps its pre-adapter facts | digest of `model_dump(mode="json")` | schema-11 digest `5d1be7c7…`; forcing schema 10 gives the base digest `928b07ac…`, so only the rebase's schema field changed | Other episode variants |
| Release batches group by franchise, window and binge rule | same focused run; saved 28 Nov items plus marked mutations | 7 batch tests pass; saved day gives 2 in-window bands and 4 outside-window reasons | A live 13-show same-day corpus day |
| Grab uses real GraphQL with provenance | `grab_watching.py` under memguard 1500/900; `watching_grab.window`, `counts.refusals` | 10 new bundles, 33 items each, 17 unique requests, 73 replays, one `josh:not_found`; wall 15 s | AniList data before/after those dates beyond the queried window |
| Routes fired | `evidence/real-days/ROUTES-FIRED.md` from `routes-fired.json` | `anime.grid` on 5 grab days and one scenario; `news.front` on one; both frames | Final rebased engine SHA: the reel was rendered before the 42ea7bbb rebase |
| Changed files are clean | ruff, pyrefly, lint-imports on touched Python files | ruff rc=0 after import sort; pyrefly 0 errors; import-linter 13 kept, 0 broken | Whole-repo lint/type state |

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
- Open art defect outside this lane: the paper does not print `Entry.batch` as an `Ep 07-09` range band; route fires, renderer does not draw it. BL-1 owns `flow/form_*`.
- Reel artifacts were rendered before the 42ea7bbb rebase; heavy lock was held by merge-batch-3, so the final revision was not re-shot.

## Terminal Status
- **Current state:** EVIDENCE exit; all ruled code and data landed, rebased onto 42ea7bbb.
- **Next action:** Owner judges the sheets; a separate art lane makes the renderer print the range band, then re-shoot on a free heavy lock.
- **PR:** none
- **Merge commit:** none

## Verification

Focused commands only; never `make verify-fast` or `verify-full`. Record exact commands and results in Claims.
