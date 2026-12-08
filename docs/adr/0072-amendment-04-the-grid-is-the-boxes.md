# ADR-0072 amendment 04: the grid is the box's, per role

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** **proposed** (2026-11-11). This record states a debt and does not authorise code.
  The work it describes lands **after** the review of the second stance (`TASK-DK0344`), with
  `intent/voice.py` in its brief.
- **Date:** 2026-11-11.
- **Amends:** [ADR-0072](0072-composition-architecture-draft.md) §6, milestone F1 — *"the engine
  reads stances as data"*. It does not amend amendment 01, 02 or 03.
- **Related:** `TASK-DK0298` (the page has columns), `TASK-DK0320` (a period is not a device),
  `TASK-DK0324` (the stance is chosen from the material), `docs/paper-stance-build.md` §"The
  stance file", `stance/data/signal.toml`.

## Context

A stance states its measure as one preference list (`columns_body`). `placement.grid_of` tries that
list against the box and writes the first legal count into `PageBox.columns` — **one integer for the
whole edition**. `furniture.page_grid(box, role, number)` then reads that integer, and the page's
role and number, to decide the columns a page draws.

The second stance (`signal`, three columns) showed what that wiring cannot say, in measured numbers
on the frozen corpus:

1. **The number is not a per-role number.** `review.monotone` on `long-read` A4 falls from a
   14-page two-column run to a 13-page three-column run, and no further. 13 of the 16 pages carry
   the same **role** (`reading`): the sequence plans four pages and pages 5..14 are `role_for`'s
   continuation, so no role→columns table can vary them.
2. **The structural event is not reachable.** The owner's ruling (TASK-DK0320) says a page changes
   its measure only when it earns it — a section boundary, a device that spans the measure, or the
   story's end. `page_grid` reads a number, so those events cannot reach it.
3. **The band is stated twice, and guessed once.** `body_grid.rule` states the stance's band
   (26-45 for `signal`); the per-page `PageGrid.as_dict` states the paper's (30-45) from a constant.
   The two disagree for the first stance that does not draw the paper's count.
4. **A third stance cannot be chosen.** `voice.choose_stance` computes the day's roles with
   Broadside as the reference and tries Broadside first, so the reference voice is eligible for
   every day it can print. `signal` serves all four frozen days and is chosen by none.

## Decision

The stance states the grid it draws **per role**, and that grid — the counts, the band, and the
runs a dense measure may take — travels with the page box, where the page's own arithmetic reads it.

The shape is four lines:

1. `PageBox` gains one defaulted field: the stance's grid, a small frozen type from the stance
   package (the role counts and the band it was judged against).
2. `placement.grid_of` sets that field from the stance it already holds.
3. `furniture.page_grid` reads the field. It states the band the box carries, so the per-page band
   and the edition's band cannot disagree.
4. A structural event — a boundary or a spanning device — may end a dense run. A page **number** may
   not: that is the period the owner retired.

The automatic choice of a stance is `TASK-DK0324`'s, and it is the same debt seen from the other
side: until a stance is scored against the material, a third file is a stance the paper can print
and cannot pick.

## Consequences

- **Until then the stride does not exist.** `furniture` holds no rule that varies a page's measure
  by its number, and a dense stance keeps its measure from the first page of a read to the last. A
  run of fourteen identical pages is recorded as **the read**, not as a failure of the grid.
- A second dense stance inherits the debt: it will draw its count on every page too.
- The per-page `rule` remains the paper's until the box carries the stance's. A plan that states
  `characters: 27.1` beside `rule: [30, 45]` is the debt, visible in the artifact.
