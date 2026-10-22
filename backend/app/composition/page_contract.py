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
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.composition.typography import TypeSpec, clip_to_lines, measure_chars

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
EDITION_PAGES_MAX = 24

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
    "tile": 10,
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


# --- The snapshot the check reads ------------------------------------------


@dataclass(frozen=True, slots=True)
class PlacementRow:
    """One printed row, as the check and the database see it.

    `role` is the reading unit the row prints at, not the column default the
    database stores: the caller derives it from the frozen layout's block style
    and the block's span, exactly as the composer did.
    """

    item: str
    section: str
    block: str
    page: str
    row: int
    col: int
    span: int
    rows: int
    part: int = 1
    parts: int = 1
    role: str = "story"

    @property
    def bottom(self) -> int:
        return self.row + self.rows


@dataclass(frozen=True, slots=True)
class PageSnapshot:
    """One edition's placements, plus the page plan they were made under."""

    rows: tuple[PlacementRow, ...]
    page_count: int
    rows_per_page: int
    section_pages: Mapping[str, int | None] = None  # type: ignore[assignment]
    columns: int = GRID_COLUMNS
    content_width_px: int = 0
    gutter_px: int = GRID_GUTTER_PX

    def __post_init__(self) -> None:
        if self.section_pages is None:
            object.__setattr__(self, "section_pages", {})

    @property
    def pages(self) -> tuple[str, ...]:
        seen: list[str] = []
        for row in self.rows:
            if row.page not in seen:
                seen.append(row.page)
        return tuple(seen)

    def to_json(self) -> dict[str, object]:
        """The snapshot as data: the format the replay fixture and the CLI use."""
        return {
            "page_count": self.page_count,
            "rows_per_page": self.rows_per_page,
            "columns": self.columns,
            "content_width_px": self.content_width_px,
            "gutter_px": self.gutter_px,
            "section_pages": dict(self.section_pages),
            "rows": [
                {
                    "item": row.item,
                    "section": row.section,
                    "block": row.block,
                    "page": row.page,
                    "row": row.row,
                    "col": row.col,
                    "span": row.span,
                    "rows": row.rows,
                    "part": row.part,
                    "parts": row.parts,
                    "role": row.role,
                }
                for row in self.rows
            ],
        }

    @classmethod
    def from_json(cls, payload: Mapping[str, object]) -> PageSnapshot:
        """Read a snapshot written by `to_json` (a fixture, or the CLI)."""
        raw_rows = payload.get("rows")
        rows = (
            tuple(
                PlacementRow(
                    item=str(entry["item"]),
                    section=str(entry["section"]),
                    block=str(entry["block"]),
                    page=str(entry["page"]),
                    row=int(entry["row"]),  # type: ignore[arg-type]
                    col=int(entry["col"]),  # type: ignore[arg-type]
                    span=int(entry["span"]),  # type: ignore[arg-type]
                    rows=int(entry["rows"]),  # type: ignore[arg-type]
                    part=int(entry.get("part", 1)),  # type: ignore[arg-type]
                    parts=int(entry.get("parts", 1)),  # type: ignore[arg-type]
                    role=str(entry.get("role", "story")),
                )
                for entry in raw_rows
                if isinstance(entry, Mapping)
            )
            if isinstance(raw_rows, list)
            else ()
        )
        section_pages = payload.get("section_pages")
        return cls(
            rows=rows,
            page_count=int(payload.get("page_count", 0)),  # type: ignore[arg-type]
            rows_per_page=int(payload.get("rows_per_page", 0)),  # type: ignore[arg-type]
            section_pages=(
                {
                    str(key): (value if isinstance(value, int) else None)
                    for key, value in section_pages.items()
                }
                if isinstance(section_pages, Mapping)
                else {}
            ),
            columns=int(payload.get("columns", GRID_COLUMNS)),  # type: ignore[arg-type]
            content_width_px=int(payload.get("content_width_px", 0)),  # type: ignore[arg-type]
            gutter_px=int(payload.get("gutter_px", GRID_GUTTER_PX)),  # type: ignore[arg-type]
        )


@dataclass(frozen=True, slots=True)
class Violation:
    """One broken bound. `code` is stable; the UI renders `detail`.

    `severity` separates a broken bound ("error": the page is wrong and the
    composer refuses it) from an advisory one ("warn": the page prints but a
    reader would notice). Density and fill are advisory because a paper with a
    single long read on a page is legitimate; clipping and off-grid rows are
    not.
    """

    code: str
    page: str
    detail: str
    severity: str = "error"

    def __str__(self) -> str:
        return f"{self.severity}: {self.page}: {self.code} — {self.detail}"


class PageContractError(Exception):
    """A placement set that does not satisfy the contract.

    Raised by `place()`, which means the composer would rather fail than store
    a page the renderer has to clip.
    """

    def __init__(self, violations: tuple[Violation, ...]) -> None:
        self.violations = violations
        super().__init__("; ".join(str(v) for v in violations))


# --- Unit measurement ------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Clip:
    """The text a reading unit prints, and what it cost."""

    text: str
    lines: int
    truncated: bool


def clip_lines(text: str, spec: TypeSpec, max_lines: int) -> Clip:
    """Clip `text` to at most `max_lines` at a word boundary, with an ellipsis.

    The measurement lives in `typography.clip_to_lines`; this function only
    names the contract's units on top of it, so there is one clipper, not two.
    """
    clipped, lines = clip_to_lines(text, spec, max_lines)
    return Clip(clipped, lines, truncated=clipped != text)


def brief_text(item_text: str, spec: TypeSpec) -> Clip:
    """The body text a brief prints: at most BRIEF_BODY_LINES lines."""
    return clip_lines(item_text, spec, BRIEF_BODY_LINES)


def brief_headline(title: str, spec: TypeSpec) -> Clip:
    """The headline a brief prints: at most BRIEF_HEADLINE_LINES lines."""
    return clip_lines(title, spec, BRIEF_HEADLINE_LINES)


def pointer_headline(title: str, spec: TypeSpec) -> Clip:
    """The headline a pointer prints: at most POINTER_MAX_LINES lines."""
    return clip_lines(title, spec, POINTER_MAX_LINES)


def text_columns(span: int, *, columns: int = GRID_COLUMNS) -> int:
    """How many text columns a block of this span sets."""
    return 2 if min(span, columns) >= TEXT_COLUMNS_MIN_SPAN else 1


def column_px_of(
    span: int,
    text_columns_count: int,
    *,
    content_width_px: int,
    columns: int = GRID_COLUMNS,
    gutter_px: int = GRID_GUTTER_PX,
) -> int:
    """The text width of one column inside a block covering `span` columns."""
    block_px = (content_width_px + gutter_px) * span // columns - gutter_px
    if text_columns_count <= 1:
        return block_px
    return max(1, (block_px - (text_columns_count - 1) * gutter_px) // text_columns_count)


def min_reading_span(
    spec: TypeSpec,
    *,
    content_width_px: int,
    columns: int = GRID_COLUMNS,
    gutter_px: int = GRID_GUTTER_PX,
) -> int:
    """The narrowest span whose one-column measure keeps MIN_MEASURE_CHARS.

    A block authored narrower than this is widened by the composer: a line of
    16 characters is not a reading line, whatever the layout asked for.
    """
    for span in range(1, columns + 1):
        if (
            measure_of(
                span,
                1,
                spec,
                content_width_px=content_width_px,
                columns=columns,
                gutter_px=gutter_px,
            )
            >= MIN_MEASURE_CHARS
        ):
            return span
    return columns


def measure_of(
    span: int,
    text_columns_count: int,
    spec: TypeSpec,
    *,
    content_width_px: int,
    columns: int = GRID_COLUMNS,
    gutter_px: int = GRID_GUTTER_PX,
) -> int:
    """Characters per line of a block, at the width its type is set to."""
    return measure_chars(
        spec,
        column_px_of(
            span,
            text_columns_count,
            content_width_px=content_width_px,
            columns=columns,
            gutter_px=gutter_px,
        ),
    )


# --- The check -------------------------------------------------------------


def _rectangles_overlap(a: PlacementRow, b: PlacementRow) -> bool:
    if a.page != b.page:
        return False
    across = a.col < b.col + b.span and b.col < a.col + a.span
    down = a.row < b.bottom and b.row < a.bottom
    return across and down


def _check_grid(
    rows: Sequence[PlacementRow], columns: int, rows_per_page: int, out: list[Violation]
) -> None:
    """1. Grid confinement: a page is a grid, and nothing prints outside it."""
    for row in rows:
        if row.span < 1 or row.span > columns:
            out.append(
                Violation(
                    "grid_span",
                    row.page,
                    f"{row.block} spans {row.span} of {columns} columns",
                )
            )
        if row.col < 0 or row.col + row.span > columns:
            out.append(
                Violation(
                    "grid_column",
                    row.page,
                    f"{row.block} starts at column {row.col} and spans {row.span}, "
                    f"past column {columns}",
                )
            )
        if row.rows < 1:
            out.append(Violation("grid_rows", row.page, f"{row.block} prints {row.rows} rows"))
        if row.row < 0 or row.bottom > rows_per_page:
            out.append(
                Violation(
                    "grid_rows",
                    row.page,
                    f"{row.block} prints rows {row.row} to {row.bottom} of {rows_per_page}",
                )
            )


def _check_overlaps(rows: Sequence[PlacementRow], out: list[Violation]) -> None:
    """Two blocks may share a band, never a cell."""
    for index, row in enumerate(rows):
        for other in rows[index + 1 :]:
            if _rectangles_overlap(row, other):
                out.append(
                    Violation(
                        "overlap",
                        row.page,
                        f"{row.block} overlaps {other.block} "
                        f"(rows {max(row.row, other.row)} to {min(row.bottom, other.bottom)})",
                    )
                )


def _check_continuation(rows: Sequence[PlacementRow], columns: int, out: list[Violation]) -> None:
    """2. A continuation takes the full width, from column 0."""
    for row in rows:
        if row.part > 1 and (row.col != 0 or row.span != columns):
            out.append(
                Violation(
                    "continuation_width",
                    row.page,
                    f"{row.block} part {row.part} starts at column {row.col} "
                    f"spanning {row.span}; a continuation takes the full width",
                )
            )


def _check_page_budget(
    snapshot: PageSnapshot, by_page: Mapping[str, Sequence[PlacementRow]], out: list[Violation]
) -> None:
    """3. The paper is finite, the sections are not (ADR-0019)."""
    if len(by_page) > EDITION_PAGES_MAX:
        out.append(
            Violation(
                "edition_page_ceiling",
                ", ".join(sorted(by_page)),
                f"the paper prints {len(by_page)} pages; the ceiling is {EDITION_PAGES_MAX}",
            )
        )
    if snapshot.page_count != len(by_page):
        out.append(
            Violation(
                "page_count",
                "—",
                f"the plan says {snapshot.page_count} pages; the rows are on {len(by_page)}",
            )
        )


def _check_units(rows: Sequence[PlacementRow], out: list[Violation]) -> None:
    """4. Reading units stay within their bounds."""
    for row in rows:
        if row.role in ("brief", "rail") and row.rows > BRIEF_ROWS_MAX:
            out.append(
                Violation(
                    "brief_rows",
                    row.page,
                    f"{row.block} prints {row.rows} rows as a brief; "
                    f"the maximum is {BRIEF_ROWS_MAX}",
                )
            )
        if row.role in ("brief", "rail") and (row.parts > 1 or row.part > 1):
            out.append(
                Violation("brief_parts", row.page, f"{row.block} is a brief in {row.parts} parts")
            )
        if row.role == "pointer" and row.rows > POINTER_MAX_LINES:
            out.append(
                Violation(
                    "pointer_lines",
                    row.page,
                    f"{row.block} prints {row.rows} rows as a pointer; "
                    f"the maximum is {POINTER_MAX_LINES}",
                )
            )


def _check_type(by_page: Mapping[str, Sequence[PlacementRow]], out: list[Violation]) -> None:
    """5a. A page holds at most `TYPE_SIZES_PER_PAGE_MAX` reading sizes, all on the ladder."""
    for page, page_rows in by_page.items():
        sizes = {ROLE_TYPE_PX.get(row.role, ROLE_TYPE_PX["story"]) for row in page_rows}
        if len(sizes) > TYPE_SIZES_PER_PAGE_MAX:
            out.append(
                Violation(
                    "type_sizes",
                    page,
                    f"{len(sizes)} reading sizes "
                    f"({', '.join(str(size) for size in sorted(sizes))})",
                )
            )
        outside = sorted(size for size in sizes if size not in TYPE_LADDER)
        if outside:
            out.append(Violation("type_ladder", page, f"sizes outside the ladder: {outside}"))


def _check_measure(
    snapshot: PageSnapshot,
    type_spec: TypeSpec,
    rows: Sequence[PlacementRow],
    out: list[Violation],
) -> None:
    """5b. No reading unit is set below the minimum measure."""
    for row in rows:
        count = 1 if row.role in ("brief", "rail", "pointer") else text_columns(row.span)
        chars = measure_of(
            row.span,
            count,
            type_spec,
            content_width_px=snapshot.content_width_px,
            columns=snapshot.columns,
            gutter_px=snapshot.gutter_px,
        )
        if chars < MIN_MEASURE_CHARS:
            out.append(
                Violation(
                    "measure",
                    row.page,
                    f"{row.block} sets {chars} characters per line; the minimum is "
                    f"{MIN_MEASURE_CHARS}",
                )
            )


def _check_furniture(
    snapshot: PageSnapshot, by_page: Mapping[str, Sequence[PlacementRow]], out: list[Violation]
) -> None:
    """6. Furniture rows, entry points per page, and the page's foot."""
    first_page = next(iter(by_page))
    last_page = max(by_page, key=lambda page: page)
    for page, page_rows in by_page.items():
        head = min(row.row for row in page_rows)
        allowance = (
            NAMEPLATE_ROWS_MAX + FURNITURE_ROWS_MAX if page == first_page else FURNITURE_ROWS_MAX
        )
        if head > allowance:
            out.append(
                Violation(
                    "head_rows",
                    page,
                    f"furniture takes {head} rows; the budget is {allowance}",
                )
            )
        entries = [row for row in page_rows if row.part == 1]
        if len(entries) > ENTRY_MAX_PER_PAGE:
            out.append(
                Violation(
                    "entry_points",
                    page,
                    f"{len(entries)} entry points; the maximum is {ENTRY_MAX_PER_PAGE}",
                )
            )
        if not entries:
            # A continuation page, already counted by rule 2.
            continue
        bottoms = max(row.bottom for row in page_rows)
        if page != last_page and bottoms < snapshot.rows_per_page - STRIP_ROWS:
            out.append(
                Violation(
                    "page_fill",
                    page,
                    f"the page ends at row {bottoms} of {snapshot.rows_per_page} "
                    f"and is not the paper's last",
                    severity="warn",
                )
            )


def check(snapshot: PageSnapshot, *, type_spec: TypeSpec | None = None) -> tuple[Violation, ...]:
    """Every violation of the contract in one snapshot, in page order.

    The checker is the only implementation of these bounds. `place()` calls it
    and refuses a plan with any violation; the CLI calls it on stored editions;
    the tests call it on both. Each rule is one function, in the order the
    contract states them; `check` is their walk.
    """
    violations: list[Violation] = []

    if snapshot.rows_per_page < PAGE_ROWS_MIN:
        violations.append(
            Violation(
                code="page_rows",
                page="—",
                detail=(
                    f"{snapshot.rows_per_page} rows per page, below the {PAGE_ROWS_MIN} minimum"
                ),
            )
        )

    rows = snapshot.rows
    if not rows:
        return tuple(violations)

    by_page: dict[str, list[PlacementRow]] = {}
    for row in rows:
        by_page.setdefault(row.page, []).append(row)

    _check_grid(rows, snapshot.columns, snapshot.rows_per_page, violations)
    _check_overlaps(rows, violations)
    _check_continuation(rows, snapshot.columns, violations)
    _check_page_budget(snapshot, by_page, violations)
    _check_units(rows, violations)
    _check_type(by_page, violations)
    if type_spec is not None:
        _check_measure(snapshot, type_spec, rows, violations)
    _check_furniture(snapshot, by_page, violations)
    return tuple(violations)


__all__ = [
    "BODY_PX",
    "BRIEF_BODY_LINES",
    "BRIEF_HEADLINE_LINES",
    "BRIEF_ROWS_MAX",
    "BRIEF_SOURCE_ROWS",
    "EDITION_PAGES_MAX",
    "ENTRY_MAX_PER_PAGE",
    "FOOT_ROWS",
    "FURNITURE_ROWS_MAX",
    "GRID_COLUMNS",
    "GRID_GUTTER_PX",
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
    "SECTION_BAND_ROWS",
    "SHARED_LABEL_ROWS",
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
    "measure_of",
    "min_reading_span",
    "pointer_headline",
    "text_columns",
]
