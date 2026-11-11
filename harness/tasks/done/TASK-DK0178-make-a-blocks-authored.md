---
id: TASK-DK0178
title: "Make a block's authored size reach the walk"
owner: "Dhruv Khatod"
branch: ""
base: "0bd48058e5ff60d9658951f0c5172393b03076b7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-07"
updated: "2026-11-11"
---

## Goal

Two defects hid behind each other. `blocks_for_section` built every normal
`Block` without its `height`, so the reader's **Size** control reached the
surface, saved, composed — and changed nothing: every block printed "as needed".
And the tile walker spent a budget as `max(1, (budget - spent) // tile_rows)`, so
a `quarter` block with 7-row tiles printed **two** rows against a 10-row share.

The three probes that "covered" this recompiled `place_tile` from its own source,
patched `walk.place_tile`, and monkeypatched `blocks_for_section` to inject the
dropped field — proving a compiled copy while the shipped path was broken. This
task fixes both defects and replaces the probes with the contract they were
reaching for.

## Non-goals

- A new look, a new rule, or a new reason code. ADR-0044 already states both
  rules; the code did not follow them.
- A story's height. A story ends where its text ends (ADR-0044 §2); the fix does
  not make a lead bounded.
- Bumping `COMPOSER_VERSION`: the placement contract and the index space are
  unchanged, only which items a height-authored block takes.

## Definition
- **Beyond the ask:** a top engineer notices that the probes were *shaped* by the
  bug — one was even named `test_authored_block_height_is_not_passed_to_service_walk`
  — and that the workaround (injecting `height` after `blocks_for_section`) is
  what made the green suite lie. So the fix removes the workaround, deletes the
  probes, and states the contract in tests that assert the premise too (an entry
  block that quietly became a story would otherwise "pass" by ignoring its size).
- **Raw material:** `blocks_for_section` (the dropped field), `walk_tiles.place_tile`
  (the budget arithmetic), ADR-0044 §2–§4, and the three probe files.
- **Method and tools:** fix the forwarding, fix the arithmetic, then write the
  contract: forwarding, a cap, no extra page, whole entries for an entry look.
  Delete the probes and the monkeypatches that invented the missing field.
- **Independent proof:** `test_block_height.py` (5 tests, all through
  `ComposeService`); the full backend suite passes with no assertion loosened;
  the deleted probe names no longer appear.
- **Rewritten ask:** "Make an authored block size bound what the block spends, and
  replace the probes that patched around the broken path with contract tests."

## Budget
- max_attempts: 3
- max_duration: 3h
- max_tool_calls: 120

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `selection.blocks_for_section`: carry `height` onto the `Block`.
2. `walk_tiles.place_tile`: the first row may exceed the budget only when
   nothing has printed yet.
3. `backend/tests/test_block_height.py`: forwarding, cap, no extra page, whole
   entries — proved through the service, no patching.
4. Delete `test_dk0164_height_boundary_probe.py`,
   `test_dk0164_height_service_probe.py`, `test_dk0164_attempt_service_probe.py`.
5. `docs/KNOWN-ISSUES.md`: a RESOLVED entry, because this is the class of defect
   that file exists for.

## Progress
- 2026-11-08: found while converting the height probes (item 4 of the composer
  audit). Their `monkeypatch.setattr(selection_module, "blocks_for_section", ...)`
  was the tell: the test injected the field the product dropped.
- 2026-11-08: the entry-block test's first version passed for the wrong reason.
  The paper's opening block is pinned to the lead role, a lead is a story, and a
  story ignores a height — so it printed everything and proved nothing. The test
  now puts the block after a quiet front section and asserts the resolved look is
  `line` before asserting anything about the budget.
- 2026-11-08: full backend suite 1604 passed, 6 skipped.

## Recall
### 2026-11-08T00:00:00+00:00 composition: ADR-0044, ADR-0052, TASK-DK0164

## Artifacts
- `backend/app/services/selection.py`, `backend/app/composition/walk_tiles.py`
- `backend/tests/test_block_height.py`
- `docs/KNOWN-ISSUES.md`

## Claims
- kind: command_ran
  command: uv run pytest backend/tests -q
  result: pass (1604 passed, 6 skipped)
- kind: criterion_met
  criterion: an authored height changes what a block prints
  evidence: test_a_block_size_reaches_the_walk — a quarter tile block prints
    some of 12 videos and cuts the rest with params.reason "height"
- kind: criterion_met
  criterion: a height is a cap, not a licence to overrun
  evidence: test_a_grid_never_spends_more_than_its_share — one 7-row row inside
    a 10-row share, not two
- kind: criterion_met
  criterion: a height never adds a page
  evidence: test_a_size_never_adds_a_page — 30 videos, height "page", every
    placement on A1, the rest cut for "height"
- kind: criterion_met
  criterion: an entry look spends its share on whole entries
  evidence: test_an_entry_block_spends_its_share_on_whole_entries, with the
    resolved look asserted as `line`
- kind: criterion_met
  criterion: no test patches around a missing field any more
  evidence: the three probes are deleted; `grep -r "blocks_for_section"" backend/tests`
    finds no monkeypatch

## Blockers
- none

## Terminal Status
- **Current state:** work complete, awaiting review
- **Next action:** review. A reader with a sized block will see fewer entries from
  today, because the size finally applies.
- **PR:**
- **Merge commit:**

## Verification

``` bash
uv run pytest backend/tests -q
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
