"""How many rows a plan says a placement takes, and which author said so.

The plan measures; the edition draws. This module is the arithmetic between the two, split out of
`plan_rows` because mapping a plan to rows and deciding **how tall** a placement is are two
responsibilities: the first is about identity, ranges and order; the second is about three numbers
and the scope each is stated in. `plan_rows` keeps the map; this keeps the heights.

**Three numbers, each with a scope that must not be guessed.**

- `used_px` is a **total over the page's columns** - the paginator fills column one, then column
  two, and `capacity = (content_h - reserve) x columns` - so the divisor is `columns x row_px`.
  The fixture's A1 states `used_px 352.8 = 205.2 + 147.6`, its two placements, on a page whose
  `grid.columns` is 2, and draws 108px of body against the 205.2 charged: `205.2 / 2 = 102.6`.
- The head is the **page's** `head_px`, not the region's `head.h_px`. The region's box describes
  the plan's head step, not the sheet: A1 alpha states 259.3 and draws 76.8, and A2's
  continuation states 95.0 while printing no head at all.
- The plan's px and the sheet's rows are **two stated units**: `used_px` is px at the plan's own
  row (`page["row_px"]`, 22.5 in the fixture); the sheet draws at the paper's (`leading`, 26
  there). Callers pass the larger of the two, so the same rows never come out short.

A plan that states nothing keeps the estimate (`rows_of_block`), and the caller records
`rows.source` so a fallback is never read as the plan's number. A stated sheet - the index, the
close - states no height at all (its `used_px` is 0.0, and `reserve_px` is a role budget, not
content), so it books `TWO_ROWS` and says so.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

STATED = "stated"
"""The height came from a number the plan states (`used_px`, `head_px`)."""

FALLBACK = "fallback"
"""The height is this module's estimate: the plan stated no height, and the row says so."""

TWO_ROWS = 2
"""What a stated sheet books when the plan states no height for it: two rows, not a measurement."""


def rows_of_block(block: Mapping[str, Any], *, chars: int, leading: float, width: int) -> int:
    """The rows one block takes at the paper's measure: the **fallback**, never the rule.

    The plan is the only author of how many rows a placement takes (`stated_rows`): it measured the
    region in its own grid and stated the result. This estimate re-wraps the text at the paper's
    characters-per-line instead, and the two disagree by nine rows on `mixed-day` A4 page 3, which
    drew past its allocation and printed its next section's label over the last paragraph. So it is
    read **only** where the plan states nothing - a legacy plan, or a page whose spend it left at
    zero - and a plan that states a height is charged that height, right or wrong. A picture takes
    the rows its box costs, the same 0.66-of-the-measure rule the DEV plan route uses.
    """
    if block.get("kind") == "image":
        return max(1, round(width * 0.66 / max(1, leading)))
    if block.get("kind") == "list":
        text = " ".join(str(one) for one in block.get("items") or ())
    else:
        text = str(block.get("text") or "")
    return max(1, math.ceil(len(text) / chars))


def page_columns(page: Mapping[str, Any]) -> int:
    """How many columns the page's body is set in, as the plan states it (`grid.columns`).

    A body page's `used_px` is a **total over its columns**: the paginator fills column one, then
    column two, and `capacity = (content_h - reserve) x columns`. The fixture's A1 proves the scope
    in one line - `used_px 352.8 = 205.2 + 147.6`, its two placements, on a page whose
    `grid.columns` is 2 - and its drawn body is 108px against the 205.2 charged, which is
    `205.2 / 2 = 102.6`. Dividing by the row unit alone doubled (or tripled) every multi-column
    page, which is the charge this module had for one day.
    """
    grid = page.get("grid")
    columns = grid.get("columns") if isinstance(grid, Mapping) else None
    return columns if isinstance(columns, int) and columns > 0 else 1


def prints_head(region: Mapping[str, Any]) -> bool:
    """Does the sheet print a head above this region? The plan says so, per region.

    A continuation prints the running head and a jump line, never the title again, and the plan
    states that as `continued`. A region that is not continued opens a piece and prints one.
    """
    return not bool(region.get("continued"))


def stated_body_rows(
    *,
    page: Mapping[str, Any],
    placement: Mapping[str, Any] | None,
    alone: bool,
    row_px: float,
) -> int | None:
    """The body rows the plan states for one region, or `None` when it states no spend.

    **The scope is the page's columns.** `used_px` is the total over the page's `columns` - the
    paginator fills column one, then column two, and `capacity = (content_h - reserve) x columns` -
    so the divisor is `columns x row_px`, not `row_px`. The fixture's A1 states
    `used_px 352.8 = 205.2 + 147.6`, its two placements, on a page whose `grid.columns` is 2, and
    draws 108px of body against the 205.2 charged: `205.2 / 2 = 102.6`. Dividing by the row unit
    alone doubled every multi-column page.

    **Two row units, both stated.** `used_px` is px at the plan's own row (`page["row_px"]`, 22.5 in
    the fixture); the sheet draws at the paper's (`leading`, 26 there). The caller passes the
    larger of the two, so the same rows never come out short on the sheet.

    A spend of zero states no height: `folding` moves a block onto a page after that page was
    measured, and the fixture's A2 prints one block on a page whose `used_px` is 0.0.
    """
    if placement is not None:
        spent = placement.get("used_px")
    else:
        spent = page.get("used_px") if alone else None
    if not isinstance(spent, int | float) or spent <= 0:
        return None
    return max(1, math.ceil(spent / (row_px * page_columns(page))))


def stated_extra_rows(*, page: Mapping[str, Any], region: Mapping[str, Any], row_px: float) -> int:
    """The rows the sheet prints **around** the body, from what the plan states for them.

    - **Head**: the **page's** `head_px`, and only on a region that prints a head (`prints_head`).
      It is not the region's `head.h_px`: that number describes the plan's head step, not the
      sheet. The fixture's A1 alpha states 259.3 and draws 76.8 (3.4x), and A2's continuation
      states 95.0 while printing no head at all - charging the region's box added air to one cell
      and to a cell that draws nothing.
    - **Jump**: one row when the plan states that the page continues a piece (`jump_in`) and this
      region is a continuation, because the sheet prints a line for it and the plan states the
      fact with no px.

    These rows are added to the body's, stated or estimated: a region whose spend the plan never
    stated still prints its head and its jump.
    """
    rows = 0
    if prints_head(region):
        head_px = page.get("head_px")
        if isinstance(head_px, int | float) and head_px > 0:
            rows += max(1, math.ceil(head_px / row_px))
    elif page.get("jump_in"):
        rows += 1
    return rows


def charged_placement(page: Mapping[str, Any], index: int, story: str) -> Mapping[str, Any] | None:
    """The placement whose spend is this region's, when the plan states one it can be sure of.

    A page states `placements` only when it carries more than one (`TASK-DK0341`), in the order the
    regions print, so the nth region that prints blocks is the nth placement. The item is checked
    as well: a plan whose orders disagree is not a plan this reader can attribute a spend to, and
    it falls back rather than charge one region's height to another.
    """
    placements = page.get("placements")
    if not isinstance(placements, Sequence) or len(placements) <= index:
        return None
    stated = placements[index]
    if not isinstance(stated, Mapping):
        return None
    if str(stated.get("item") or "") != story:
        return None
    return stated


def sheet_rows(page: Mapping[str, Any]) -> int:
    """The rows a sheet that prints no region takes, and it is **the fallback**: two rows.

    The index and the close page state their words (`index`, `counts`, `archive`, `list`,
    `briefs`) and **no height**: their `used_px` is 0.0. `reserve_px` is not a height either - it
    is the room a role's furniture is charged before a row is placed, the budget a body page spends
    on its head and chrome - and reading it as the sheet's content charged 243.3px for a sheet that
    draws 54px. So the sheet keeps the two rows this module booked before, and every row it books
    carries `rows.source: fallback` so no reader can take the plan for an author of a height it
    never stated. The statement itself belongs in `intent/plan.py`.
    """
    del page  # stated for the signature: the day this module can read a height, it reads it here
    return TWO_ROWS
