"""The page's numbers: every bound the contract states, and the picture's kind.

These are the constants of `docs/page-contract.md` §1-§6, one section per

bound, plus how a picture prints (`figure_kind`). They are the vocabulary

the snapshot, the measurement and the check all speak (`page_contract.py`

keeps the design doc and the public face).

"""

from __future__ import annotations

import re
from collections.abc import Mapping
from functools import lru_cache

# --- 1. Grid confinement ---------------------------------------------------

GRID_COLUMNS = 12

# A page must hold at least this many rows of type. A geometry below it is a
# configuration error, not a page: the checker reports it instead of drawing a
# three-line sheet.
PAGE_ROWS_MIN = 24

# The grid's own spacing, in px. Frozen on the edition; the checker needs it to
# reproduce the composer's column arithmetic.
GRID_GUTTER_PX = 12

# --- 2. Continuation -------------------------------------------------------

# A story continues, at full width, for as many pages as it needs: a section
# finishes its stories (ADR-0019). A story's part count is therefore bounded by
# the paper's page ceiling, not by the section's declared pages.
#
# Rows a "Continued on A3" line takes. It prints only when a part splits.
JUMP_ROWS = 1

# Rows the foot line takes when the paper's ceiling cuts a story:
# "The rest of this story is in your reader." Two, not one: the line itself
# plus the clearance the last paragraph's margin needs above it. Charging one
# row clipped the last three pixels of the line in the browser.
FOOT_ROWS = 2

# --- 3. Page budget --------------------------------------------------------

# A section's declared `pages` is a floor, not a ceiling (ADR-0019). The paper
# grows until its stories end, so the only hard bound is the edition's own: a
# single edition prints at most this many pages. It is a safety valve against a
# corrupt or enormous item, not a design tool; only at the ceiling is a story
# cut, and only there does the foot line print.
#
# The bound itself is an operator knob (`Settings.edition_pages_max`, default
# 100): EDITION_PAGES_MAX is the contract's stated default, and
# `edition_pages_max()` resolves the configured value for the running process.
# The import is lazy so this pure-vocabulary module stays importable without
# dragging configuration into every consumer at import time.
EDITION_PAGES_MAX = 100


@lru_cache(maxsize=1)
def edition_pages_max() -> int:
    """The configured edition page ceiling (default: EDITION_PAGES_MAX).

    Cached: settings are boot-time configuration, and the sheet asks on
    nearly every page turn. Tests that need another ceiling patch the
    consumer module's `edition_pages_max` reference, not the environment.
    """
    try:
        from app.config import load_settings

        return int(load_settings().edition_pages_max)
    except Exception:
        return EDITION_PAGES_MAX

# A page may end this many rows short of the bottom edge and still be finished
# (the soft bottom, docs/composer-design.md §5.1). A page that ends shorter is
# a violation unless it is the paper's last page.
STRIP_ROWS = 4

# --- 4. Reading units ------------------------------------------------------

# A brief is atomic: one headline of at most two lines and at most four lines
# of body, set at the ladder's 13 px step (the rail prints smaller than the
# lead body it teases, docs/in-brief-rail-design.md). Its body is clipped to
# those four lines, at a word boundary, and the clipped text is stored on the
# placement so the renderer prints exactly what the composer charged
# (`display.brief`). It never continues and never jumps.
BRIEF_HEADLINE_LINES = 2
BRIEF_BODY_LINES = 4
# The source line: each brief prints its source, in micro type, on the row
# beneath its body (docs/page-contract.md §4). It is charged, not guessed: the
# renderer prints the line the composer stored, and the checker counts the row
# against the bound below.
BRIEF_SOURCE_ROWS = 1
# Headline rows + body rows + the source row + the one-row clearance beneath
# them.
BRIEF_ROWS_MAX = BRIEF_HEADLINE_LINES + BRIEF_BODY_LINES + BRIEF_SOURCE_ROWS + 1

# A pointer prints a headline and nothing else: no body, no deck, no byline.
POINTER_MAX_LINES = 2

# A listings line is one entry of a `line` block: title, subtitle and the
# badge on one line, wrapped to at most two. It is the narrowest look, and the
# floor every other look narrows to (design §5.3).
LINE_MAX_LINES = 2

# A `row` entry is a thumbnail beside a title of at most two lines and a meta
# line of at most one (design §5.4). The summary prints only at span 8+.
ROW_TITLE_LINES = 2
ROW_META_LINES = 1
ROW_SUMMARY_LINES = 1

# A `tile` is a picture at the block's one aspect, then a caption: a title of
# at most two lines and a subtitle of one (design §5.5).
TILE_TITLE_LINES = 2
TILE_SUBTITLE_LINES = 1

# An `agenda` entry is a time stub beside a title of at most two lines and a
# meta line of one, under a day header that costs a row on each day change
# (design §5.6).
AGENDA_TITLE_LINES = 2
AGENDA_META_LINES = 1
DAY_HEADER_ROWS = 1

# --- 5. Measure and type ---------------------------------------------------

# A line of type narrower than this is not readable at arm's length. The
# composer never sets a reading unit below it (a span that would is set as a
# brief, which uses the full width of its block), and the checker measures
# every placement.
MIN_MEASURE_CHARS = 20

# The reading ladder, in px. A size belongs to a job: the lead's headline, a
# story's headline, body text (also the deck and pull-quote), a label (also
# the rail brief, which prints a step under the body it teases), and the
# smallest furniture. Nothing prints below the floor.
TYPE_LADDER: tuple[int, ...] = (38, 22, 17, 13, 10)
MIN_TYPE_PX = 10
# The body step of the ladder, named because the pull-quote is pinned to it:
# the quote prints at the size of the text it interrupts, and it must not
# follow the brief role when that role moves (docs/in-brief-rail-design.md).
BODY_PX = 17
# A page draws at most this many reading sizes: a page with five is a page
# without a hierarchy.
TYPE_SIZES_PER_PAGE_MAX = 4

# The role a block prints at decides its size, and the composer measures
# exactly that size. The renderer reads the same map from the edition.
ROLE_TYPE_PX: dict[str, int] = {
    "lead": 38,
    "story": 22,
    "brief": 13,
    "rail": 13,
    "panel": 17,
    # Each look names its own key, so no look borrows another role's size and
    # a later change to one cannot move the other (lesson 99120574).
    "line": 13,
    "row": 13,
    "agenda": 13,
    "tile": 10,
    # A contents line is a listings line: same step, so a page that mixes them
    # does not pay a second reading size (ADR-0045 §5).
    "contents": 13,
}

# --- 6. Furniture and the foot ---------------------------------------------

# The nameplate describes the paper, so it is drawn on the paper's first page
# only and may take this many rows. Every other furniture block (a section
# band, a shared-sheet department label, a panel header and foot) comes out of
# this budget. A page whose furniture exceeds it has no room for the news.
NAMEPLATE_ROWS_MAX = 6
FURNITURE_ROWS_MAX = 3

# The rows the composer reserves for the paper's furniture. The masthead is the
# paper's, the band is a section's first page, the label is a section that
# starts below another one on a shared sheet.
MASTHEAD_ROWS = 6
# The index line under the nameplate: "Inside · Front Page A1 · Art B3". It is
# one row of the paper's own furniture, and the composer reserves it before the
# page is solved because the number of sections is known up front. It comes out
# of FURNITURE_ROWS_MAX, so a first page still spends at most 6 + 3 rows above
# its first block. Skipped when the paper has one section: an index of one entry
# is noise, and the paper would pay a row for it (ADR-0047).
INSIDE_ROWS = 1
SECTION_BAND_ROWS = 2
SHARED_LABEL_ROWS = 2

# A media panel is furniture plus pictures: a header above the tiles and one
# line below them. The composer reserves both; the renderer draws both.
PANEL_HEADER_ROWS = 2
PANEL_FOOTER_ROWS = 1

# Entry points: a page that opens nothing is a continuation page, which is how a
# story finishes inside the paper (ADR-0019). The maximum is a density sanity
# bound: a page with more than this many units has no headline left to lead it.
ENTRY_MAX_PER_PAGE = 24

# The narrowest span that sets a story's body in two columns. Below it the two
# halves would be narrower than the minimum measure (a six-column story gives
# 19 characters a line at this page size), so the story keeps one wide measure.
# Kept here so the composer, the checker and the renderer share one rule.
TEXT_COLUMNS_MIN_SPAN = 7


# --- 6b. Pictures ----------------------------------------------------------

# Not every picture is a photograph. A Substack or Ghost post decorates its
# section breaks with long, thin divider images (a 1503x65 linebreak), and an
# author's small logo or icon is a picture too. Inflating either to the story's
# measure prints a smeared band where the writer drew a line. The source's own
# dimensions decide how a picture prints:
#
# - a **rule** (aspect at least RULE_MIN_ASPECT) prints as a thin centred line,
#   RULE_WIDTH_FRACTION of the column wide. It is a decoration, not a photo.
# - a **small** picture (a source no wider than SMALL_MAX_PX) prints at its own
#   size, never upscaled, and never taller than SMALL_MAX_ROWS.
# - everything else is a **picture** and breaks the text: it spans the story's
#   whole measure, cropped to a box no taller than FIGURE_MAX_ROWS rows.
#
# Dimensions come from the block (`width`, `height`) when the extractor stored
# them, and otherwise from the source URL, which names its own size
# (`..._1503x65.png`). A picture with no known size is treated as a picture.
RULE_MIN_ASPECT = 6.0
RULE_WIDTH_FRACTION = 0.25
SMALL_MAX_PX = 300
SMALL_MAX_ROWS = 12
FIGURE_MAX_ROWS = 14

# A divider often states no height at all (`floating_linebreak_600px-1.png`),
# so its name is the only size hint there is. A decoration prints as a line.
_DECORATION = re.compile(r"line-?break|divider|separator|ornament|flourish", re.IGNORECASE)

# `1503x65` in a file name or a CDN path. Anchored on the last path segment so a
# query string or a CDN prefix cannot supply the numbers.
_DIMENSIONS = re.compile(r"(\d{2,5})x(\d{2,5})(?=[^0-9x]|$)")


def image_size(block: Mapping[str, object]) -> tuple[int, int] | None:
    """The picture's source size in pixels, or None when it is not stated."""
    width = block.get("width")
    height = block.get("height")
    if isinstance(width, int) and isinstance(height, int) and width > 0 and height > 0:
        return width, height
    url = block.get("url")
    if not isinstance(url, str):
        return None
    path = url.split("?", 1)[0].rsplit("/", 1)[-1]
    match = _DIMENSIONS.search(path)
    if match is None:
        return None
    return int(match.group(1)), int(match.group(2))


def figure_kind(
    block: Mapping[str, object],
    *,
    rule_min_aspect: float = RULE_MIN_ASPECT,
    small_max_px: int = SMALL_MAX_PX,
) -> str:
    """How a picture prints: `rule`, `small` or `picture` (docs §6)."""
    size = image_size(block)
    if size is None:
        return "rule" if _is_decoration(block) else "picture"
    width, height = size
    if width / height >= rule_min_aspect:
        return "rule"
    if width <= small_max_px:
        return "small"
    return "picture"


def _is_decoration(block: Mapping[str, object]) -> bool:
    """True for a picture whose own name says it is a printed line."""
    url = block.get("url")
    return isinstance(url, str) and _DECORATION.search(url.rsplit("/", 1)[-1]) is not None
