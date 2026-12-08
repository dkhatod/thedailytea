---
id: TASK-DK0568
title: "Fix the reds the integration gate reaches: corpus-absent skips and the Anime desk's oracles"
owner: "Dhruv Khatod"
branch: ""
base: "0b9d91e8ded76e0f1e315d92feab1f0fd066dfe6"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-07"
updated: "2026-12-07"
---

## Goal

The backend fast suite reaches its end with no new red on a checkout that has no `harness-local/`,
and every oracle that assumed the anime form draws on the Watching desk names the Anime desk the form
draws on since ADR-0148.

Done means `uv run pytest backend/tests -q -m "not slow"` with `harness-local/corpus` moved aside
reports 4814 passed and only the reds `docs/composition-engine-gaps.md` GAP-09 lists.

## Non-goals

- The engine behaviours the remaining reds name: the printed ledger settling `0.0`, a `form` mark not
  carrying its picture, a continuation repeating a word, `desk_for`'s stated-vs-claim order, the
  variety baselines. Each belongs to its own lane and is recorded in GAP-09 instead.
- Any style rule and any flow behaviour. One production file changes: the YouTube still address.

## Definition

- **Assumptions and readings:** CI runs `pytest -x`, so it reported one red of seventy-five; reading
  "fix the reds" as "the gate must reach its end", the target is the whole suite with the corpus
  moved aside. The Anime desk is read as a shipped top-level section (it states `position: 11`, and
  `test_topic_desks` places it in the front), so an oracle that forced `watching` is stale rather
  than a behaviour change.
- **Questions asked:** none needed — each fix is one of three mechanical kinds: a skip guard for
  untracked material, a desk name the style already states, or a fixture that collided with a row the
  style ships.
- **Beyond the ask:** measure the suite the way a runner sees it (corpus moved aside) instead of only
  the first failure, so the PR is green rather than one red shorter, and record every remaining red
  against the lane that owns it.
- **Raw material:** the failing nodes themselves; `docs/composition-engine-gaps.md` GAP-09;
  `backend/tests/private_study.py`, which states the rule a corpus-reading test follows; and the
  commits that moved the ground (`cd178a99` the Anime desk, `55d148a3` the departments, `981fb02c`
  paper settings).
- **Method and tools:** `pytest -n 6` with `harness-local/corpus` renamed; `pyrefly`, `ruff`,
  `ruff format`; `git checkout <ref> -- backend/app` to place a red before a commit.
- **Independent proof:** the command a CI runner runs, and the same suite with the corpus present, so
  a skip cannot hide a test that is broken where the corpus exists.
- **Rewritten ask:** make `uv run pytest backend/tests -q -m "not slow"` pass on a checkout without
  `harness-local/`, changing test oracles and one still-address defect, and record in GAP-09 every red
  that belongs to another lane.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** the CI job in `.github/workflows/verify.yml`, which runs `pytest -x` on a
  checkout without `harness-local/`; and the developer's own `make verify-fast`.
- **Plausible failure:** a skip guard that hides a test broken where the corpus *is* present, and a
  desk name changed in a fixture that reading the page would contradict.
- **Falsifier:** the suite run twice — corpus absent (what CI sees) and corpus present (what a
  developer sees) — and, for the still address, `test_curated_facts.py` plus
  `test_curated_facts_source_chrome.py`, which pin the payload's host and its rendition ladder.

## Plan
1. Run the whole fast suite with the corpus moved aside, and group the reds by cause.
2. Fix the three mechanical kinds (skip guard, desk name, colliding fixture) and the still address.
3. Run the suite both ways; record what remains, and why it is another lane's, in GAP-09.

## Progress
- 2026-12-07: 75 reds found (CI's `-x` showed one). Groups: corpus-absent oracles, the Anime desk's
  route ownership, `_still_base` rebuilding a placeholder address, stale seats/mockup/fixture oracles,
  and six engine behaviours left to their lanes. 24 reds remain, all recorded in GAP-09.
- 2026-12-08: measured at `8003496e` with nothing else running: **20 failed, 4817 passed**, every
  one named in GAP-09. Two lessons paid on the way: a suite run is not evidence while another job
  holds the corpus (they rename `harness-local/corpus` and each other's results lie), and a plan's
  geometry is measured from one process, not from a suite.

## Recall
### 2026-12-08T00:00:55+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/composition-engine-gaps.md` GAP-09 (re-measured 7 December 2026)
- `frontend/src/lib/curated/fixtures/lead.json` (regenerated, not hand-edited)

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| the fast suite passes on a checkout without the owner's corpus, apart from the documented reds | `mv harness-local/corpus /tmp/c && uv run pytest backend/tests -q -m "not slow" -n 6`, alone (nothing else touching the corpus) -> summary line | at `8003496e`: 20 failed, 4817 passed, 230 skipped, 4 xfailed (was 75 failed, 4768 passed). Every one of the 20 is named in GAP-09 | the 20 belong to other lanes; none is proved fixed here |
| a YouTube still is rebuilt on the payload's host and the video's own id | `uv run pytest backend/tests/test_curated_clean_beacon.py backend/tests/test_curated_facts.py backend/tests/test_curated_facts_source_chrome.py backend/tests/test_curated_picture_renditions.py -q` | 126 passed | a payload whose still names another video's file is not measured against a real capture |
| types, lint and formatting are clean | `uv run pyrefly check . --project-excludes 'harness-local/**' --project-excludes 'frontend/scripts/**'`; `uv run ruff check backend/`; `uv run ruff format --check <changed files>` | 0 errors; all checks passed; 21 files already formatted | a full `make verify-fast` (svelte-check, import-linter) did not run in this session |
| the committed reader fixture is the engine's output | `uv run python -c 'from app.curated.dev.skeleton import write_fixture; write_fixture()'` then `uv run pytest backend/tests/test_curated_dev_skeleton.py -q` | 6 passed | the reader page that draws the fixture was not rendered again |
| every touched test file is green, apart from the reds GAP-09 lists | `uv run pytest <the 21 touched test files> -q -n 4` | 130 passed, 10 failed (all named in GAP-09) | the corpus-present run of the whole suite times out locally (only corpus-heavy modules are slow) |

## Blockers
- none

## Terminal Status
- **Current state:** the mechanical reds are fixed. At `8003496e`, corpus absent and alone:
  20 failed, 4817 passed — each red named in GAP-09 with the lane it belongs to.
- **Next action:** the ledger cluster (GAP-09's first remaining row) is the biggest and needs its own
  task.
- **PR:** none yet
- **Merge commit:** —

## Verification

``` bash
make verify-fast
```
