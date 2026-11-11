---
id: TASK-DK0170
title: "Split the compose service at its three seams"
owner: "Dhruv Khatod"
branch: ""
base: "670a493caad3d8c82a49156e1f8dac5b7d2b7960"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-07"
updated: "2026-11-11"
---

## Goal

`backend/app/services/compose.py` holds one job per phase it runs, and no phase reads
another phase's locals. Concretely: the file is under 700 lines, selection, the
hand-back, Contents and the row values each live in their own module, and every
backend test passes with the composer version unchanged.

## Non-goals

- `composition/walk.py` (1,134 lines). The walk is the hot geometry path; it needs
  its own gate and its own evidence (ADR-0054 "Alternatives").
- Any behaviour change. The paper this produces must be the paper it produced
  before: same placements, same rows, same reasons, `COMPOSER_VERSION` unmoved.
- `composition/measure.py` (710 lines) and `composition/plan.py` (481).
- New settings, new reason codes, new endpoints.

## Definition
- **Beyond the ask:** the ask is "split the big file". A top engineer splits it *at
  the domain's own vocabulary* and then closes the gap the split exposes: feed
  matching was documented as "the caller owns source/tag resolution"
  (`composition.pipeline.select`) while living in a service classmethod. It now
  lives in `composition/feed.py` with a protocol instead of a repository import,
  and the third caller (`services/source_tag_report.py`) uses it instead of
  reaching into a service.
- **Raw material:** `docs/ARCHITECTURE.md` §5 (layers), `docs/composition.md` §2
  and §6, ADR-0045/0052/0053 (the three phases that grew the file), the module
  docstrings of `composition/*.py`, and the uncommitted tree as it stands.
- **Method and tools:** read every caller before moving a function; move code by
  anchor-checked line ranges, never by retyping a body; `Selected`/`Recovered`
  as the phase results; ruff + Pyrefly after each stage; the full backend suite
  after each stage; independent proof below.
- **Independent proof:** (a) the full backend suite — 1,554 tests — passes with
  no test changed except the ones that patched a moved name, and the patches are
  test-only simulations, not assertions; (b) `make verify-fast` (ruff, Pyrefly,
  import-linter, harness tests, svelte-check, OpenAPI drift); (c) `COMPOSER_VERSION`
  is unchanged, which is the repository's own statement that the paper is the
  same paper.
- **Rewritten ask:** "Split `services/compose.py` at the seams its own phases
  already have — selection, the hand-back, Contents, the row values — into modules
  that take arguments and return one value each, moving the feed rule into the
  composition layer where the pipeline already says it belongs, with no behaviour
  change and the gate green at every stage."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 400

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `composition/items.py` — the read row to `BlockItem` conversion, behind a
   `Candidate` protocol, plus the `Pending` map both later phases write.
2. `services/edition_writer.py` — `write_edition`, `item_row`, `cut_row`.
3. `composition/contents.py` — `reserve`, `fill`, `refresh`, `story_rows`.
4. `composition/recovery.py` — `recover`, `Recovered`, the target search, the
   claim-row drop. `reason()` moves to `composition/arrange.py` so all three
   phases build the stored shape one way.
5. `services/selection.py` — the layout walk as `select_sections` returning
   `Selected`, with `block_priority` and `blocks_for_section`.
6. `composition/feed.py` — `Feed`, `feed_of`, `selects`, `matches` (a generic over
   the row type, so callers keep their own).
7. Rewrite the `compose.py` module docstring as the phase map; add ADR-0054;
   point `docs/composition.md` §6 and `docs/composer-extensibility.md` at the new
   homes.

## Progress
- 2026-11-08: confirmed the split with the owner: its own task, compose.py's three
  seams (recovery, contents, edition writer) plus the selection phase, and
  `walk.py` explicitly out of scope.
- 2026-11-08: stages 1–6 landed one at a time, each with the full backend suite
  green before the next. Line counts: compose 1,570 → 580; selection 489; writer
  131; feed 145; contents 236; recovery 233; items 91.
- 2026-11-08: `reason()` moved to `composition/arrange.py` next to the cut codes,
  because three modules now build the stored reason shape and one copy is the only
  way they cannot drift.
- 2026-11-08: three call sites followed the move. `services/source_tag_report.py`
  used `ComposeService._feed_match`; two height probes patched
  `ComposeService._blocks_for_section`; four test files called
  `ComposeService._feed_match` / `_feed_of`. All now point at the owning module.
- 2026-11-08: `make verify-fast` green on the final revision; full backend suite
  1,554 passed, 6 skipped.

## Recall
### 2026-11-07T20:34:37+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- ADR: `docs/adr/0054-split-the-compose-service.md`
- New modules: `backend/app/composition/items.py`, `backend/app/composition/feed.py`,
  `backend/app/composition/contents.py`, `backend/app/composition/recovery.py`,
  `backend/app/services/selection.py`, `backend/app/services/edition_writer.py`
- `backend/app/services/compose.py` 1,570 → 580 lines
- Prior task: TASK-DK0164 (the hand-back this split was earned inside)

## Claims
- kind: command_ran
  command: uv run pytest backend/tests -q
  result: pass (1554 passed, 6 skipped)
- kind: command_ran
  command: make verify-fast
  result: pass (1176 passed, Pyrefly 0 errors, svelte-check 0 errors)
- kind: file_exists
  path: backend/app/services/selection.py
- kind: file_exists
  path: backend/app/composition/recovery.py
- kind: file_exists
  path: docs/adr/0054-split-the-compose-service.md
- kind: criterion_met
  criterion: compose.py is under 700 lines, one job per phase, no phase reads
    another's locals
  evidence: 580 lines; `plan()` is a phase call chain; `Selected` and `Recovered`
    are the only cross-phase values (ADR-0054 table)
- kind: criterion_met
  criterion: every backend test passes with the composer version unchanged
  evidence: 1554 passed; `COMPOSER_VERSION = "8"` untouched

## Blockers
- none

## Terminal Status
- **Current state:** work complete, awaiting review
- **Next action:** human review of ADR-0054, then the PR
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
