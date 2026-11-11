---
id: TASK-DK0073
title: "A section's pages are a budget it honours"
owner: "Dhruv Khatod"
branch: ""
base: "6a3e459c4279fb37041958c40e547b8377f72455"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-30"
updated: "2026-10-31"
---

## Goal

A section prints inside the pages it was given. `Section.pages` is a cap the
walk honours by giving up its weakest items (last block first, last item first,
the opening item never), each recorded as `cut_moved_for_space` with
`reason: "budget"` and left unseen. A section with `pages: null` grows with its
content and only the paper's ceiling bounds it.

## Non-goals

- Row-level shrinking and the bottom strip (slice 6). A section that is three rows
  over still gives up a whole item.
- The holdover query and promotion (slice 5's other half). The threshold that
  promotes a holdover to lead is still unspecified (§18).
- Implementing the `edition_cuts` prune job. This task records the retention
  decision (six months, longer when saved) in config and docs; the job itself is
  its own task, and the save exception needs the collections feature first.
- Changing ADR-0019: a story still finishes inside the paper, and its
  continuation pages are the story's, not the budget's.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Name the cut reason precisely (`budget` / `ceiling` /
  `front_page`) so the Left out list can say why, and record that a continuation
  page is not a section's page — otherwise a long lead would shed its own rail.
- **Raw material:** `backend/app/composition/layout.py` (`_walk_section`,
  `_place_story`, `_place_panel`), `arrange.py` (`Section.pages`),
  `docs/composer-design.md` §3.3/§8/§9, `harness/corpus/page-contract-edition-no1.json`
  (the real authored layout, `front: {pages: 1, lead + rail}`), TASK-DK0072's
  four-module rewrite.
- **Method and tools:** TDD first — the budget tests in
  `backend/tests/test_layout_pages.py` failed on the old walk (4 red). Percentage
  bench on the same shapes before and after, since the shed loop re-walks a
  section.
- **Independent proof:** `make verify-full`; the full backend suite (980) with the
  corpus edition still conforming and still printing its rail; a bench showing the
  ordinary-paper cost is within ~2 ms of the unbudgeted walk.
- **Rewritten ask:** Make `pages` a cap the composer honours, shed in priority
  order, cut by name, and never let a section's own lead or a story's
  continuation pages be mistaken for greed.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Write the failing budget tests: a section honours its pages, the last block
   sheds before the first, the opening item is never shed, a dynamic section
   grows, a greedy section does not take the next section's page.
2. `_fit_section` in `layout.py`: walk, count the reading units that started past
   the budget, shed that many in squeeze order, walk again; cut each shed item
   `cut_moved_for_space {reason: "budget"}`.
3. `_over_budget` / `_squeeze_order` / `_without`: budget counts *starts*, so a
   continuation page and a shared page are free (ADR-0018/0019).
4. `_walk_section` returns the paper it leaves (it walks on a fork), so a
   re-walk never unwinds the caller.
5. Reconcile the tests that encoded `pages` as a floor: rewrite
   `test_a_declared_page_count_is_a_floor_not_a_ceiling`, and give the rail
   fixtures `pages=None` where the subject is rail mechanics, plus one new test
   for the rail under a real budget.
6. Bench the shed loop; keep the ordinary paper within noise.
7. Docs: `docs/composer-design.md` §9 (the budget), §17 (two test rows), §6
   (retention), `docs/composition.md` §5 (`reason: "budget"`),
   `docs/data-model.md` (180 days + save exception), ADR-0033.
8. Gate: `make verify-fast`, `make verify-full`.

## Progress
- 2026-10-30: Two product decisions taken before coding — `pages` is a **hard cap
  with a one-page floor**; a cut record lives **six months** (180 days),
  longer while the reader's save exists. Recorded in ADR-0033.
- 2026-10-30: 5 budget tests written first; 4 failed on HEAD (the fifth guards the
  dynamic case). Implemented `_fit_section` + `_over_budget` + `_squeeze_order` +
  `_without`; `_walk_section` now returns a fork so a re-walk is free.
- 2026-10-30: First cut counted `Paper.own_pages`, which made a long lead a budget
  overrun: the one-page front shed its whole rail and the corpus edition lost its
  briefs (`test_edition_no1_recomposed_conforms_and_finishes_its_lead` caught it).
  The budget now counts pages where a section *starts* a reading unit, so
  continuation pages (ADR-0019) and shared pages (ADR-0018) are free and the
  corpus rail prints again.
- 2026-10-30: One-at-a-time shedding was quadratic (12 sections / 48 items:
  1454 ms). Shedding the whole overflow count per walk brings it to 344 ms; the
  ordinary paper (6 sections / 5 items) moves 13 → 14 ms, and 12 sections / 8
  items 26 → 53 ms with a budget of 2.
- 2026-10-30: Three tests encoded the old "pages is a floor" rule and were
  rewritten, not worked around: `test_a_declared_page_count_is_a_budget_not_a_floor`,
  and `_front` in `test_in_brief_rail.py` gained `pages=None` (its subject is rail
  placement) plus a new `test_a_brief_rail_over_budget_is_cut_for_space`.
- 2026-10-30: Full backend suite 980 passed / 6 skipped; config default 180 with
  `test_cut_retention_defaults_to_six_months`.

## Recall
### 2026-10-30T21:17:07+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0033-a-sections-pages-are-a-budget.md` (Proposed — gated seam)
- `backend/app/composition/layout.py` (`_fit_section`, `_over_budget`,
  `_squeeze_order`, `_without`, `_walk_section` returns a fork)
- `backend/tests/test_layout_pages.py` (5 tests, section E),
  `backend/tests/test_composition_layout.py`, `backend/tests/test_in_brief_rail.py`
- `backend/app/config.py` (`cut_retention_days = 180`), `backend/tests/test_config.py`
- docs: `docs/composer-design.md` §6/§9/§17, `docs/composition.md` §5,
  `docs/data-model.md` §8

## Claims
- kind: command_ran
  command: uv run pytest backend/tests -q
  result: pass (980 passed, 6 pre-existing skips)
- kind: gate_passed
  gate: make verify-fast
  result: pass (run by `harness task update --status READY_FOR_REVIEW`)
- kind: criterion_met
  criterion: A section prints inside the pages it was given.
  evidence: test_a_section_honours_the_pages_it_was_given,
    test_a_brief_rail_over_budget_is_cut_for_space,
    test_a_greedy_section_does_not_take_the_next_section_s_page
- kind: criterion_met
  criterion: The weakest items go first and the opening item never does.
  evidence: test_the_last_block_sheds_before_the_first,
    test_a_section_never_sheds_the_story_that_opens_it
- kind: criterion_met
  criterion: Every shed item is cut by name and stays unseen.
  evidence: plan cuts carry {reason: "budget", block, section}; dropped items are
    the ones compose leaves out of profile_item_seen (services/compose.py:439)
- kind: criterion_met
  criterion: A dynamic section still grows; the ceiling still bounds the paper.
  evidence: test_a_dynamic_section_grows_with_its_content + the existing ceiling
    tests in test_layout_pages.py
- kind: criterion_met
  criterion: The real authored edition still conforms and still prints its rail.
  evidence: test_edition_no1_recomposed_conforms_and_finishes_its_lead

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW. Code, tests, ADR-0033 (Proposed) and the doc
  changes are in the tree; the gated seam needs human review with the code.
- **Next action:** Review ADR-0033 (budget semantics and the six-month retention),
  then open the PR. The prune job and the save exception are separate tasks.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
