---
id: TASK-DK0173
title: "Split the walk at its four placement strategies"
owner: "Dhruv Khatod"
branch: ""
base: "6dd4f5c37b3eaf374ab43aee6d6df61239f8004b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"
depends_on: []        # TASK-DK0170 split the service; this splits the walk
created: "2026-11-07"
updated: "2026-11-11"
---

## Goal

`backend/app/composition/walk.py` (1,134 lines) becomes the mutable walk state plus
one module per placement strategy — tiles, contents entries, stories — and its own
strategy dispatch. No strategy reads another strategy's internals, the public names
in `walk.py` still resolve for `plan.py` and the probes, and every backend test
passes with `COMPOSER_VERSION` unmoved.

## Non-goals

- Any behaviour change. Same placements, same cuts, same reasons.
- Splitting `measure.py` (710) or `plan.py` (481).
- New looks, new strategies, or a new dispatch rule.
- The duplicate-release pass (TASK-DK0171, already landed).

## Definition
- **Beyond the ask:** a top engineer states the *seam contract* so the next strategy
  has an obvious home: a strategy takes the walk and one block, appends placements,
  returns the cursors — and never decides what runs next. They also keep the
  re-exports that `plan.py` and the probes rely on, so the split is invisible to its
  callers.
- **Raw material:** `walk.py` itself — the call graph is one-directional
  (strategies -> `open_page`, the row arithmetic, `Walk`), which is what makes the
  seam real rather than cosmetic; `docs/composer-design.md` §4; the height and
  no-fit probes that read `walk._place_tile`'s source; the `Walk` docstring's own
  account of the page cursor.
- **Method and tools:** move code by anchor-checked line ranges with the bodies
  kept byte-identical; rename only where a name must become public; ruff + Pyrefly
  after each module; the full backend suite after each stage.
- **Independent proof:** the full backend suite (1,572 tests) passes with no
  assertion changed except where a probe patches a moved name; the two probes that
  `inspect.getsource` `_place_tile` still find the guard they assert on;
  `COMPOSER_VERSION` unmoved; `make verify-fast` green.
- **Rewritten ask:** "Split `walk.py` into the mutable walk state and one module per
  placement strategy, behind a stated seam contract, keeping the public names, with
  no behaviour change and the gate green at each stage."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 250

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `walk_state.py` — `Walk`, its row arithmetic (`fit`, `fit_part`), the budget
   helpers (`budget_of`, `within`), `without_plate`, `open_page`,
   `presented_display`.
2. `walk_tiles.py` — `largest_printable_grid`, `place_tile`.
3. `walk_entries.py` — `place_entries`.
4. `walk_story.py` — `place_story`, `drain_parts`.
5. `walk.py` — the strategy dispatch (`walk_section`), section fitting
   (`fit_section`, `over_budget`, `squeeze_order`, `without`), and the public names
   re-exported so `plan.py` and the probes keep working.
6. ADR-0057, `docs/composer-design.md` §4 pointer, and this record.

## Progress
- 2026-11-08: created after the owner chose `walk.py` as the next split, once the
  composer service itself was split (TASK-DK0170, ADR-0054).
- 2026-11-08: measured the call graph before cutting: every strategy calls
  `open_page`, `fit`/`fit_part`, the budget helpers and `Walk`; no strategy calls
  another. That is the seam.
- 2026-11-08: four modules written in one pass by anchor-checked ranges with the
  bodies byte-identical; `ruff --fix` pruned the imports each module does not use.
  Sizes: walk 285, walk_state 354, walk_story 263, walk_tiles 186, walk_entries 165.
- 2026-11-08: `plan.py` now imports `walk_section` and `fit_section` (public) instead
  of `_walk_section` / `_fit_section`: two private names no longer cross a module.
- 2026-11-08: three probes followed the move. `walk._walk_section` ->
  `walk.walk_section`; `walk._place_tile` -> `walk_tiles.place_tile` (compiled
  against the strategy's own globals, patched on the orchestrator's binding, which
  is what actually gets called); the no-fit probe's frame-name check reads
  `place_tile` and `open_page`.
- 2026-11-08: `make verify-fast` green on the final revision; full backend suite
  1,575 passed, 6 skipped.

## Recall
### 2026-11-08T00:00:00+00:00 composition: RULE-006, RULE-007, ADR-0054

## Artifacts
- ADR: `docs/adr/0057-split-the-walk-at-its-strategies.md`

## Claims
- kind: command_ran
  command: uv run pytest backend/tests -q
  result: pass (1575 passed, 6 skipped)
- kind: command_ran
  command: make verify-fast
  result: pass (1191 passed, Pyrefly 0 errors, svelte-check 0 errors)
- kind: file_exists
  path: backend/app/composition/walk_state.py
- kind: criterion_met
  criterion: walk.py is the state plus one module per strategy, no strategy reads
    another
  evidence: walk 285, walk_state 354, walk_tiles 186, walk_entries 165, walk_story
    263; the call graph is one-directional (ADR-0057 table)
- kind: criterion_met
  criterion: every backend test passes with COMPOSER_VERSION unmoved
  evidence: 1575 passed; `COMPOSER_VERSION = "8"` untouched
- kind: criterion_met
  criterion: public names in walk.py still resolve for plan.py, layout.py and the
    probes
  evidence: plan.py imports walk_section/fit_section; layout.py imports Walk and
    BLOCK_LABEL; test_dk0164_service_hang_probe imports REASON_OPENING

## Blockers
- none

## Terminal Status
- **Current state:** work complete, awaiting review
- **Next action:** accept ADR-0057, then review.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
