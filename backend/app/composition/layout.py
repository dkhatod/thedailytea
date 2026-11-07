"""The layout solve: blocks, sizes, rows and pages (docs/composer-design.md §4, §5).

This module is the walk that turns a `Section` into `Placement`s on a `Paper`
(`sheet.py`), measuring with `Measurer` (`measure.py`) and scoring with the
objective in `arrange.py`. It is a pure function: no clock, no database, no
browser.

**One grid row is one body-leading step.** `row_span` and `lines` both count
reserved grid rows, so the database, the solver and the renderer cannot disagree
about height. The page is a 12-column grid; a block declares a column span and
its items stack down inside it. Two blocks share a band when their spans fit side
by side, and the band is as tall as its tallest block — which is how a newspaper
row closes.

**The solve is scored, not greedy.** A small, fixed candidate set is enumerated
in a fixed order, each candidate is laid out, and the best one wins under the
objective in `docs/composer-design.md` §5. Ties break by candidate index, so two
hosts compose the same paper. Sections are walked in order and each carries the
sheet the previous one left (ADR-0018), so a candidate is scored in the state it
would really produce, and the measurement of an item is computed once for the
whole solve rather than once per candidate (TASK-DK0072).

**Overflow is cut, and the cut says which** (`arrange.Cut`): an item that finds
no page is `cut_moved_for_space`, an indivisible body block taller than a page is
`cut_unplaceable`, and a story whose tail stops at the ceiling keeps its printed
parts and is marked `truncated`, so the page can say so.

The solve is split along its own layers, which this module keeps as the public
facade:

- `walk.py` — the strategy dispatch and the section fitting: which strategy
  walks which block, and which arrangement a section is solved in.
- `walk_state.py` — the walk itself: one paper being filled, the page cursor, what
  it holds, and what it cut. The mutable heart.
- `walk_tiles.py`, `walk_entries.py`, `walk_story.py` — one placement strategy
  each: a grid of pictures, the pointer list, and a story split across pages
  (ADR-0057).
- `plan.py` — the plan a solved walk produces: part numbering, jump pointers,
  the contract gate, and the public `place` and `solve`.
"""

from __future__ import annotations

from app.composition.arrange import (
    CUT_MOVED_FOR_SPACE,
    CUT_UNPLACEABLE,
    HEIGHTS,
    Block,
    BlockSpec,
    Cut,
    LayoutPlan,
    Section,
    blocks_of,
    candidates,
    geometry_from_layout,
    height_rows,
    honours_roles,
    pages_of,
    score,
    type_spec_from_layout,
)
from app.composition.measure import (
    BLOCK_STYLES,
    PANEL_MEDIA,
    RAIL_SPAN,
    ROLES,
    BlockItem,
    Measurer,
    Role,
    item_blocks,
    item_text,
    role_name,
    role_of,
    rows_of,
)
from app.composition.page_contract import (
    GRID_COLUMNS,
    INSIDE_ROWS,
    JUMP_ROWS,
    MASTHEAD_ROWS,
    PANEL_HEADER_ROWS,
    SECTION_BAND_ROWS,
    SHARED_LABEL_ROWS,
    STRIP_ROWS,
    text_columns,
)
from app.composition.plan import place, solve
from app.composition.sheet import (
    PAGE_SIZES_MM,
    Cursor,
    Margins,
    PageGeometry,
    Paper,
    Part,
    Placement,
)
from app.composition.typography import lines_of
from app.composition.walk import BLOCK_LABEL, Walk

__all__ = [
    "BLOCK_LABEL",
    "BLOCK_STYLES",
    "CUT_MOVED_FOR_SPACE",
    "CUT_UNPLACEABLE",
    "GRID_COLUMNS",
    "HEIGHTS",
    "INSIDE_ROWS",
    "JUMP_ROWS",
    "MASTHEAD_ROWS",
    "PAGE_SIZES_MM",
    "PANEL_HEADER_ROWS",
    "PANEL_MEDIA",
    "RAIL_SPAN",
    "ROLES",
    "SECTION_BAND_ROWS",
    "SHARED_LABEL_ROWS",
    "STRIP_ROWS",
    "Block",
    "BlockItem",
    "BlockSpec",
    "Cursor",
    "Cut",
    "LayoutPlan",
    "Margins",
    "Measurer",
    "PageGeometry",
    "Paper",
    "Part",
    "Placement",
    "Role",
    "Section",
    "Walk",
    "blocks_of",
    "candidates",
    "geometry_from_layout",
    "height_rows",
    "honours_roles",
    "item_blocks",
    "item_text",
    "lines_of",
    "pages_of",
    "place",
    "role_name",
    "role_of",
    "rows_of",
    "score",
    "solve",
    "text_columns",
    "type_spec_from_layout",
]
