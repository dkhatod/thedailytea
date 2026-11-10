# T5b: the page-1 guard, and the comparison it could not hold

- **Task:** T5b. Part 1 is a production change. Part 2 is a controlled comparison.
- **Date:** 2026-11-09.
- **Status:** Part 1 landed with its tests. Part 2 is **blocked**: arm B prints no row on any
  day this account's material offers, so there is no variable to compare. The clause that
  fails is named in §5. No render was made of an arm that does not exist, and no workbench
  render is called artifact A.

---

## 1. Part 1 — the guard

**The premise is false and the fix is small.** `services/layouts.py:373` (`sections[index:]`)
already accepts a pointer that names its own section. What was missing is the rule ADR-0045 states in
*words the code does not use* — "a page the reader has not turned to yet" — applied where pages
exist. `plan.py` computes `first_full_page` in a page letter, and the brief path beside it has
carried the equality test since it was written. The contents loop did not.

```diff
--- a/backend/app/composition/plan.py
+++ b/backend/app/composition/plan.py
@@ -135,6 +135,11 @@
         target = first_full_page.get(placement.item_version_id)
         if target is None:
             continue
+        # A pointer names a page the reader has not turned to yet (ADR-0045
+        # §2). The reader can see its own page, so naming it is a lie by
+        # redundancy; the brief path above refuses the same case with the same
+        # equality test. The block keeps its reserved rows.
+        if target == placement.page:
+            continue
         contents.append(replace(placement, display={**placement.display, "pointer": target}))
```

Six lines, one file. `services/layouts.py` and `SettingsSurface.svelte` are untouched: the save
path stays the widest set that can ever satisfy the page predicate, as T5a recommends.

**Tests** (`backend/tests/test_layout_contents.py`, +87 lines, four new, no new fixture):

| test | asserts |
|---|---|
| `test_a_pointer_that_would_name_the_page_it_prints_on_is_not_drawn` | the block stands after its story on one page: no pointer row, `plan.cuts == ()` |
| `test_a_pointer_names_the_next_page_of_its_own_section` | a two-page section: the block on A1 stores `pointer == "A2"` |
| `test_the_pointers_name_pages_in_print_order` | two targets in authored order print `B1` then `C1` |
| `test_a_dropped_pointer_does_not_move_a_story` | a dropped pointer leaves every story's page and row identical — the `story_rows` invariant `refresh` compares |

The first test is load-bearing: it **fails against the pre-change `plan.py`** (`Left contains one
more item: ('A1', 'contents')`) and passes with the guard. A test that passes either way pins
nothing.

Already covered, not re-written: an omitted or cut target draws no row and no cut row
(`test_a_pointer_whose_story_never_printed_is_not_drawn`); the reservation is `max ×
POINTER_MAX_LINES` and collapses only when no target matched (`test_contents_reservation.py`);
`from` is walked in authored order (`test_a_spec_keeps_its_targets_through_the_walk`).

**Not done, deliberately:** the validator does not refuse the own-section case (T5a §3.1 —
it would refuse a true line and open a save-path compatibility wall), and the reservation is not
reclaimed after a drop (ADR-0053: the rows are a layout fact before the solve).

---

## 2. Part 2 — the rule, fixed before the run

The pre-registration is `harness-local/probe/t5b/PLAN.md`, written before the first compose. In
short: one variable (a contents block on page 1), the account's own material and window
settings, seen state rewound between arms, both arms published and drawn by the real reader at
1440×900 and 390×844, artifact A only, and reach measured as the lowest occupied row.

**One precondition had to be added to both arms**, and it is reported as a cost, not hidden:
the stored layout's `latest` section has **no blocks**, so a pointer to it could name nothing.
The base layout therefore gives `latest` one story block. Both arms are built from that one
dict, so they still differ by exactly one block.

---

## 3. What the material is

Measured (`harness-local/probe/t5b/scan_windows.py`, all 7-day windows in the archive):

- one to four candidate items per window, bodies **4,006 – 45,623 characters**;
- stories print **in full** (ADR-0019), so one lead is 2–11 pages and the edition ceiling is
  24 pages (`page_bounds.py:54`).

Two consequences, both measured, both before any pointer is involved:

- with `latest` capped at **5**, every day tried refuses: `EditionPageLimitError` at 2026-08-01,
  08-04, 08-09, 08-16, 09-19, 10-13 — **and the stored layout itself refuses at 2026-08-09**
  (`variants.py`). The cap had to be **1** for any day to compose at all.
- with the cap at 1, every day composes to 19 pages and 23 rows, whatever the window.

## 4. The two arms

| | arm A (control) | arm B (pointer) |
|---|---|---|
| layout | base | base + `{key: inside, look: contents, from: ["latest"], max: 4}` in `front` |
| composes at 2026-08-09 | yes: 19 pages, 23 rows | see below |
| page-1 rows | lead 26 rows from row 7, four rail briefs to row 32 | identical |
| lowest occupied row on A1 | **33 of 39** (85%) | **33 of 39** |
| contents rows | — | **none** |
| contents cut rows | — | **none** |

**Arm B never printed.** Two placements were tried, both measured:

1. **First in `front`** — the composer refuses the paper:
   `PageContractError: C1: head_rows — furniture takes 10 rows; the budget is 3` at 2026-08-09,
   2026-09-19, 2026-10-13, 2025-11-01 and 2025-10-20. A contents block above the lead breaks the
   page contract.
2. **Last in `front`** — the paper composes and is **indistinguishable from arm A**: same page
   count, same 23 rows, same A1 bottom row, no `inside` row, and no cut row for the block. This
   is **not** the new guard: with the guard removed from `plan.py` the same day produces the
   same 23 rows and still no `inside` row.

**The cause is room, not semantics.** Page 1 is 33 of 39 rows full before the block is reached,
and the block's reservation is `max 4 × 2 lines = 8` rows. The later section `latest` *does*
print a story (`B9 latest/main`), so the target is populated — the failure is page 1 having
nowhere to put the block, and the block being dropped without a cut row.

**Rendered:** only the control. Edition 4 (local date 2026-08-09, 19 pages, 31 cut rows) through
the real reader at both viewports, 38 frames, every `capture-a.mjs` check passing ("no blank
frame", "no stale shutter", "every page box is whole", "viewport is 1440x900@1" / "390x844@2").

---

## 5. Verdict, clause by clause

| # | clause | verdict |
|---|---|---|
| 1 | one variable: the pointer configuration on page 1 | **partial.** The arms differ by exactly one block, but two settings-shaped preconditions had to be added to both (`latest` gains a block; its cap is 1, not 5) before any edition composes. Named, not hidden. |
| 2 | both arms rendered through the real reader at 1440 and 390, artifact A | **not run.** Arm B has no row to draw, and two identical editions are not a comparison. The control is rendered and recorded; no frame is labelled A for arm B. |
| 3 | a one-story day and a multi-story day | **partial.** Both exist as material (single-candidate windows 2026-08-16 … 2026-09-13; 2–4-candidate windows 2026-08-09, 09-19, 10-13). Neither shape produces a printed pointer row. |
| 4 | the multi-story arm must have a later section that actually prints eligible stories | **failed, with the cause named.** The later section prints (`latest/main`, page B9); the block still prints nothing because page 1 is 85% occupied before it and its 8 reserved rows have no placement. |
| 5 | per arm: half-second read, reach, loss, continuation | **not run as a comparison.** Control only: reach 33/39 rows on A1; the lead continues (parts across A1–A10); nothing lost, nothing gained. The PNGs could not be viewed in this run and the login budget blocked a DOM text read, so no visual claim is made. |
| 6 | `make verify-fast` passes | **passes** after the manager fixed the pre-existing E501 at `scripts/composition_workbench/plan_render.py:241` (a long f-string on a line of its own). Full gate: ruff clean, pyrefly 0 errors, import-linter 5 contracts kept, `pytest` 1,321 passed 6 skipped, workbench 364 passed 3 skipped, svelte-check 0 errors. Nothing in this task's diff caused the earlier failure, and the earlier text here ended mid-sentence — that is corrected. Reproduce with `make verify-fast`.wo changed files passes. |

**The experiment did not produce a pointer result** — not a positive one and not a negative one.
A failed pointer is not proof the architecture cannot deliver the experience; here there was not
even a failed pointer, because the block never reached the paper.

---

## 6. Provenance, artifact A (control only)

```yaml
artifact: A                      # published-edition render, drawn by the real reader
edition: df84816f-b8dc-4e30-a895-f0930801c50c      # number 4, local date 2026-08-09
code_revision: 3aa4c07 + this task's diff (dirty: yes)
layout_ran: composer
reader_route: /papers/fbacdab6-0b2d-4c6c-b8e2-da95ad1a85e9/editions/4
viewport: 1440x900@1
result: rendered                 # 19 pages, A1-A10, B1-B9; capture checks all PASS
partial: no
```

```yaml
artifact: A
edition: df84816f-b8dc-4e30-a895-f0930801c50c
code_revision: 3aa4c07 + this task's diff (dirty: yes)
layout_ran: composer
reader_route: /papers/fbacdab6-0b2d-4c6c-b8e2-da95ad1a85e9/editions/4
viewport: 390x844@2
result: rendered                 # 780x1688 PNGs, all 19 pages, no blank or stale frame
partial: no
```

Artifacts: `harness-local/probe/t5b/A-control/4/` (`capture.json`, `capture.log.json`, 38 PNGs),
`control-edition-2026-08-09.json` (the edition's own A1 rows), `arms.json` if a later run
completes both arms. The probe scripts are `PLAN.md`, `scan_windows.py`, `probe_days.py`,
`dump.py`, `variants.py`, `diagnose_starvation.py`, `publish_control.py`, `scratch_solve.py`,
`page1-text.mjs`.

The dev instance is unchanged: the stored layout and the seen set were restored after every
compose (`run_arms.py`, `publish_control.py` each rewind in a `finally`). Edition 2, 3 and 4 are
the account's own printed papers; 4 is this task's.

---

## 7. What remains open for ADR-0072

1. **"Page 1 invites" is blocked by two production facts that are not pointer semantics.** A
   contents block above the lead breaks the page contract (`C1 head_rows`: furniture 10 rows,
   budget 3). Below the lead and four briefs it does not fit (33 of 39 rows used, 8 reserved).
   Any "A" option in the ADR must answer where the invitation physically stands on page 1 —
   §5.4's "multi-story day where orientation might earn space" assumes room that this layout
   does not have.
2. **The earlier zero-row probe had a second cause.** Not only "the target had nothing to
   print": when the front section's rail claims the window's items, the later section's
   *selection* is empty, `fill` gives the contents block no entries, and `refresh` does not
   change it. That claim path (`cut_claimed_by_section`) is measured at 2026-11-04 and
   2026-08-09.
3. **The material is not shaped for a multi-story paper at all.** Bodies of 4k–45k characters
   printed in full mean any cap above 1 refuses at the 24-page ceiling — including the stored
   layout, before this task's block exists. The next experiment needs either a day whose lead is
   under one page or a section shape with declared page room; neither exists in this account.
4. **The probe's correction** in `production-probe.md` §2/§3 is still owed by the owner (this
   study may not edit it): the pointer may name its own section, and the own-page pointer is now
   suppressed in the plan, not at save time.
5. **The predicate is reversible by six lines.** If a later study shows a same-page pointer is
   wanted, the guard is one `if` to remove; that reversibility is why it lands as a plan-time
   predicate rather than a validator rule.
