"""The page contract: the bounds every placed page obeys (docs/page-contract.md).

This module is the **single source of truth** for the page's anatomy. The
composer imports these numbers, the conformance check imports them, and
`docs/page-contract.md` tabulates them; `test_page_contract_doc.py` fails when
the document and this module disagree, so the prose cannot drift.

A page is a 12-column grid of rows, one row per line of type. The contract
bounds six things, in the order `docs/page-contract.md` states them:

1. **Grid confinement** — a placement is inside the grid and inside its page.
2. **Continuation** — only a story continues, at full width, at most twice.
3. **Page budget** — a section prints its declared pages plus one jump.
4. **Reading units** — lead, story, brief, pointer, each with a line maximum
   and a stated truncation.
5. **Measure and type** — a minimum measure in characters, and a fixed ladder.
6. **Furniture and the foot** — bounded non-content rows and a filled page.

`check()` reports violations; it never raises, so the same function serves the
tests, the CLI and the composer. `place()` (`layout.py`) calls it and turns a
non-empty result into `PageContractError`: a composed page satisfies the
contract by construction, not by hope.

The contract is split along its own layers, which this module keeps as the

public face:

- `page_bounds.py` — the numbers: one section per bound (§1-§6).

- `page_snapshot.py` — the shapes: a printed row, a page snapshot, a violation.

- `page_measure.py` — the measurement: what a reading unit prints, at what width.

- `page_check.py` — the rules: one check per bound, and `check()`.

"""

from app.composition.page_bounds import (
    BODY_PX,
    BRIEF_BODY_LINES,
    BRIEF_HEADLINE_LINES,
    BRIEF_ROWS_MAX,
    BRIEF_SOURCE_ROWS,
    ENTRY_MAX_PER_PAGE,
    FIGURE_MAX_ROWS,
    FOOT_ROWS,
    FURNITURE_ROWS_MAX,
    GRID_COLUMNS,
    GRID_GUTTER_PX,
    INSIDE_ROWS,
    JUMP_ROWS,
    MASTHEAD_ROWS,
    MIN_MEASURE_CHARS,
    MIN_TYPE_PX,
    NAMEPLATE_ROWS_MAX,
    PAGE_ROWS_MIN,
    PANEL_FOOTER_ROWS,
    PANEL_HEADER_ROWS,
    POINTER_MAX_LINES,
    ROLE_TYPE_PX,
    RULE_MIN_ASPECT,
    RULE_WIDTH_FRACTION,
    SECTION_BAND_ROWS,
    SHARED_LABEL_ROWS,
    SMALL_MAX_PX,
    SMALL_MAX_ROWS,
    STRIP_ROWS,
    TEXT_COLUMNS_MIN_SPAN,
    TYPE_LADDER,
    TYPE_SIZES_PER_PAGE_MAX,
    figure_kind,
    image_size,
)
from app.composition.page_check import check
from app.composition.page_measure import (
    Clip,
    brief_headline,
    brief_text,
    clip_lines,
    column_px_of,
    measure_of,
    min_reading_span,
    pointer_headline,
    text_columns,
)
from app.composition.page_snapshot import PageContractError, PageSnapshot, PlacementRow, Violation
from app.core.edition_limits import EDITION_PAGES_MAX, edition_pages_max

__all__ = [
    "BODY_PX",
    "BRIEF_BODY_LINES",
    "BRIEF_HEADLINE_LINES",
    "BRIEF_ROWS_MAX",
    "BRIEF_SOURCE_ROWS",
    "EDITION_PAGES_MAX",
    "ENTRY_MAX_PER_PAGE",
    "FIGURE_MAX_ROWS",
    "FOOT_ROWS",
    "FURNITURE_ROWS_MAX",
    "GRID_COLUMNS",
    "GRID_GUTTER_PX",
    "INSIDE_ROWS",
    "JUMP_ROWS",
    "MASTHEAD_ROWS",
    "MIN_MEASURE_CHARS",
    "MIN_TYPE_PX",
    "NAMEPLATE_ROWS_MAX",
    "PAGE_ROWS_MIN",
    "PANEL_FOOTER_ROWS",
    "PANEL_HEADER_ROWS",
    "POINTER_MAX_LINES",
    "ROLE_TYPE_PX",
    "RULE_MIN_ASPECT",
    "RULE_WIDTH_FRACTION",
    "SECTION_BAND_ROWS",
    "SHARED_LABEL_ROWS",
    "SMALL_MAX_PX",
    "SMALL_MAX_ROWS",
    "STRIP_ROWS",
    "TEXT_COLUMNS_MIN_SPAN",
    "TYPE_LADDER",
    "TYPE_SIZES_PER_PAGE_MAX",
    "Clip",
    "PageContractError",
    "PageSnapshot",
    "PlacementRow",
    "Violation",
    "brief_headline",
    "brief_text",
    "check",
    "clip_lines",
    "column_px_of",
    "edition_pages_max",
    "figure_kind",
    "image_size",
    "measure_of",
    "min_reading_span",
    "pointer_headline",
    "text_columns",
]
