"""The printed page: geometry, the placement row, and the one page cursor.

The composer used to keep the page in five mutable variables — a sheet dataclass,
a section page counter, a block row counter, a set of printed pages and a
"paper sheet" string — and rolled them back by index when an item did not fit.
That is where a page could be opened twice, numbered twice, or left off the
paper while the masthead was charged to it (TASK-DK0072).

Here the page is a value. `Cursor` is the sheet being filled and `Paper` is the
paper printed so far. Every operation returns a new `Paper`, so a placement that
does not fit is simply a state nobody keeps. Three facts live here and nowhere
else:

- **A page number is minted when a placement lands on it**, so the paper's pages
  are `A1..An` with no gap, and a page that prints nothing spends no number.
- **The nameplate belongs to the first page that prints** (`content_top`), so it
  cannot be charged to a page that was abandoned.
- **The paper's ceiling is one check** in `open_page`, so every caller — a story,
  a panel, a drained tail — meets the same bound and can record the same cut.

One grid row is one body-leading step (`docs/page-contract.md`), so `row_span`
and `lines` are the same measurement and the database, the solver and the
renderer cannot disagree about height.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from app.composition.page_contract import (
    BRIEF_BODY_LINES,
    BRIEF_HEADLINE_LINES,
    BRIEF_SOURCE_ROWS,
    EDITION_PAGES_MAX,
    ENTRY_MAX_PER_PAGE,
    FIGURE_MAX_ROWS,
    MASTHEAD_ROWS,
    PANEL_FOOTER_ROWS,
    PANEL_HEADER_ROWS,
    ROLE_TYPE_PX,
    RULE_MIN_ASPECT,
    RULE_WIDTH_FRACTION,
    SECTION_BAND_ROWS,
    SHARED_LABEL_ROWS,
    SMALL_MAX_PX,
    SMALL_MAX_ROWS,
    TEXT_COLUMNS_MIN_SPAN,
    TYPE_LADDER,
)

if TYPE_CHECKING:  # `measure` imports this module, so these are types only
    from app.composition.measure import BlockItem, Role

# mm → px at the CSS reference resolution. Integer arithmetic after this.
_DPI = 96
_MM_PER_INCH = 25.4


def _mm_px(mm: int) -> int:
    return round(mm * _DPI / _MM_PER_INCH)


# Page sizes in millimetres, portrait. The reader picks one; it is frozen into
# the edition with the rest of the geometry.
PAGE_SIZES_MM: dict[str, tuple[int, int]] = {
    "a4": (210, 297),
    "letter": (216, 279),
}

#: The margins a page can print. Below the floor the foot rule and its label do
#: not fit; above the ceiling an A4 page keeps 130 x 217 mm of type, which is
#: still a page a reader recognises. The save path refuses the rest, so a client
#: cannot blank a paper by asking for 300 mm margins.
MARGIN_MIN_MM = 10
MARGIN_MAX_MM = 40


@dataclass(frozen=True, slots=True)
class Margins:
    """Page margins in millimetres.

    The foot is the tightest of the four: a printed sheet reads as finished when
    the type runs close to the bottom edge, so the bottom margin is 10mm while
    the head keeps 18mm for the running head and the nameplate. Ten millimetres
    still holds the 10px foot rule and its label, and it buys a line of type on
    every page.
    """

    top: int = 18
    right: int = 16
    bottom: int = 10
    left: int = 16

    def __post_init__(self) -> None:
        if min(self.top, self.right, self.bottom, self.left) < 0:
            raise ValueError("margins cannot be negative")

    def to_json(self) -> dict[str, int]:
        return {"top": self.top, "right": self.right, "bottom": self.bottom, "left": self.left}


@dataclass(frozen=True, slots=True)
class PageGeometry:
    """The frozen page: size, margins and the 12-column grid."""

    page: str = "a4"
    columns: int = 12
    gutter_px: int = 12
    margin_mm: Margins = field(default_factory=Margins)

    def __post_init__(self) -> None:
        if self.page not in PAGE_SIZES_MM:
            raise ValueError(f"unknown page size: {self.page!r}")
        if self.columns < 1 or self.gutter_px < 0:
            raise ValueError("the grid needs at least one column and a non-negative gutter")

    @property
    def width_px(self) -> int:
        width_mm, _ = PAGE_SIZES_MM[self.page]
        return _mm_px(width_mm)

    @property
    def height_px(self) -> int:
        _, height_mm = PAGE_SIZES_MM[self.page]
        return _mm_px(height_mm)

    @property
    def content_width_px(self) -> int:
        return self.width_px - _mm_px(self.margin_mm.left) - _mm_px(self.margin_mm.right)

    @property
    def content_height_px(self) -> int:
        return self.height_px - _mm_px(self.margin_mm.top) - _mm_px(self.margin_mm.bottom)

    def span_px(self, span: int) -> int:
        """Text width of a block covering `span` columns, gutters included."""
        if not 1 <= span <= self.columns:
            raise ValueError(f"span {span} is outside 1..{self.columns}")
        return (self.content_width_px + self.gutter_px) * span // self.columns - self.gutter_px

    def rows_per_page(self, leading_px: int) -> int:
        if leading_px <= 0:
            raise ValueError("leading must be positive")
        return self.content_height_px // leading_px

    def page_rows(self, leading_px: int, *, masthead: bool = False) -> int:
        """Rows a page can hold. The first page of the paper gives up rows to
        the masthead."""
        rows = self.rows_per_page(leading_px)
        if masthead:
            return max(1, rows - MASTHEAD_ROWS)
        return rows

    def to_json(self) -> dict[str, object]:
        """The frozen page box, so a renderer needs no page-size table."""
        return {
            "page": self.page,
            "columns": self.columns,
            "gutter_px": self.gutter_px,
            "margin_mm": self.margin_mm.to_json(),
            "width_px": self.width_px,
            "height_px": self.height_px,
            "content_width_px": self.content_width_px,
            "content_height_px": self.content_height_px,
            # The renderer draws the page's furniture from these numbers; it
            # keeps no copy of them (docs/page-contract.md).
            "contract": {
                "masthead_rows": MASTHEAD_ROWS,
                "section_band_rows": SECTION_BAND_ROWS,
                "shared_label_rows": SHARED_LABEL_ROWS,
                "panel_header_rows": PANEL_HEADER_ROWS,
                "panel_footer_rows": PANEL_FOOTER_ROWS,
                "entry_max": ENTRY_MAX_PER_PAGE,
                "type_px": dict(ROLE_TYPE_PX),
                "type_ladder": list(TYPE_LADDER),
                "text_columns_min_span": TEXT_COLUMNS_MIN_SPAN,
                # Pictures are measured, so their boxes are frozen too: a
                # renderer that guessed a different ratio would draw rows the
                # composer never charged (docs/page-contract.md §6).
                "plate_aspect": [3, 2],
                "figure": {
                    "rule_min_aspect": RULE_MIN_ASPECT,
                    "rule_width_fraction": RULE_WIDTH_FRACTION,
                    "small_max_px": SMALL_MAX_PX,
                    "small_max_rows": SMALL_MAX_ROWS,
                    "figure_max_rows": FIGURE_MAX_ROWS,
                },
                "brief": {
                    "headline_lines": BRIEF_HEADLINE_LINES,
                    "body_lines": BRIEF_BODY_LINES,
                    "source_rows": BRIEF_SOURCE_ROWS,
                },
            },
        }


@dataclass(frozen=True, slots=True)
class Placement:
    """Where one item sits. Mirrors the `edition_items` placement columns."""

    item_version_id: uuid.UUID
    section_key: str
    block_key: str
    page: str
    row: int
    col: int
    col_span: int
    row_span: int
    role: str = "main"
    lines: int = 0
    part: int = 1
    parts: int = 1
    block_start: int = 0
    block_end: int = 0
    continues_on_page: str | None = None
    continued_from_page: str | None = None
    # What the renderer prints for a bounded reading unit. A brief stores the
    # clipped headline and body text it was charged for (`display.brief`); a
    # story whose text ran past the contract stores `display.truncated`. The
    # composer and the page therefore read one value, not two rules.
    display: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Note:
    """A quiet section's line, at the place the section would have printed.

    A note is not a placement: it names no item, cuts nothing, and no block owns
    it. It costs one row of the paper, and the composer records the page and row
    so a stored edition prints it where it was charged (ADR-0047). The title and
    the sentence come from the layout at compose time, so the note never repeats
    the section's own copy.
    """

    section_key: str
    page: str
    row: int


@dataclass(frozen=True, slots=True)
class Part:
    """One part of a story that still needs a page of its own.

    A part is deferred when the text runs past the bottom of the page it
    started on. It carries the rows it still owes, and the cursor into them.
    """

    item: BlockItem
    section_key: str
    block_key: str
    span: int
    rows: tuple[int, ...]
    cursor: int
    role: Role
    display: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Cursor:
    """One sheet, and how far its current band has filled.

    `content_top` is the nameplate's rows, set only on the paper's first page.
    `band_top` is content-relative, so a placement's grid row is
    `content_top + band_top + band_row + label_rows`.
    """

    letter: str
    number: int = 1
    content_top: int = 0
    band_top: int = 0
    band_row: int = 0
    band_height: int = 0
    col: int = 0
    first_band: int = 0
    committed: bool = False
    # True when the section that owns this band started below another one and
    # charged a shared department label: the block under it needs no second
    # heading.
    section_label: bool = False

    @property
    def ref(self) -> str:
        return f"{self.letter}{self.number}"

    def capacity(self, geometry: PageGeometry, leading_px: int) -> int:
        return geometry.rows_per_page(leading_px) - self.content_top

    def room(self, geometry: PageGeometry, leading_px: int, *, label_rows: int = 0) -> int:
        return self.capacity(geometry, leading_px) - (self.band_top + self.band_row + label_rows)

    def grid_row(self, label_rows: int = 0) -> int:
        return self.content_top + self.band_top + self.band_row + label_rows


@dataclass(frozen=True, slots=True)
class Paper:
    """The paper printed so far: the sheet being filled and the pages it used."""

    page: Cursor
    pages: tuple[str, ...] = ()
    printed: int = 0
    own_pages: int = 0
    masthead: str | None = None
    # The letter the current section prints under. It differs from `page.letter`
    # when a section starts below another one on a shared sheet: the sheet keeps
    # its letter, the section's own next page takes its own.
    section_letter: str = "A"
    # Rows the paper's first page gives up to the nameplate. Zero when a caller
    # lays a page out without one (the grid mechanics tests).
    masthead_rows: int = MASTHEAD_ROWS

    # --- reading -----------------------------------------------------------

    @property
    def page_count(self) -> int:
        return len(self.pages)

    def room(self, geometry: PageGeometry, leading_px: int, *, label_rows: int = 0) -> int:
        return self.page.room(geometry, leading_px, label_rows=label_rows)

    def grid_row(self, label_rows: int = 0) -> int:
        return self.page.grid_row(label_rows)

    def at_ceiling(self) -> bool:
        return len(self.pages) >= EDITION_PAGES_MAX

    # --- moving ------------------------------------------------------------

    def start_section(self, letter: str, geometry: PageGeometry, leading_px: int) -> Paper | None:
        """Begin a section on the sheet the previous one left.

        A sheet is a sheet: a section that ends a page short does not open a
        fresh page above a hole (ADR-0018). But a page carries one department
        heading: only a page whose first band is inside the furniture budget
        may take a shared label, so the page's first placement never sits below
        the contract's allowance (page-contract §7).

        Returns `None` at the paper's ceiling: nothing more can print.
        """
        printed = self.printed + 1
        page = self.page
        first_of_paper = not self.pages
        if not page.committed:
            # The sheet carries nothing yet, so it is nobody's: the opening
            # section takes it, and the nameplate keeps the paper's first page.
            band = 0 if first_of_paper else SECTION_BAND_ROWS
            page = replace(
                page,
                letter=letter,
                number=1,
                band_top=band,
                band_row=0,
                band_height=0,
                col=0,
                first_band=band,
            )
            return replace(self, page=page, printed=printed, own_pages=0, section_letter=letter)

        room_left = page.capacity(geometry, leading_px) - (page.band_top + page.band_height)
        if page.first_band == 0 and room_left > SHARED_LABEL_ROWS + 1:
            # A page that opened without a band can take a two-row department
            # label below what is already printed on it.
            page = replace(
                page,
                band_top=page.band_top + page.band_height + SHARED_LABEL_ROWS,
                band_row=0,
                band_height=0,
                col=0,
                section_label=True,
            )
            return replace(self, page=page, printed=printed, own_pages=0, section_letter=letter)

        if self.at_ceiling():
            return None
        page = Cursor(
            letter=letter,
            number=1,
            band_top=SECTION_BAND_ROWS,
            first_band=SECTION_BAND_ROWS,
        )
        return replace(self, page=page, printed=printed, own_pages=0, section_letter=letter)

    def new_page(self) -> Paper | None:
        """This section's next page. `None` at the paper's ceiling."""
        if self.at_ceiling():
            return None
        first_of_paper = not self.pages
        # A section's own first page carries its department band; every page
        # after it starts at the top, because a story that continues owns it.
        band = SECTION_BAND_ROWS if self.own_pages == 0 and not first_of_paper else 0
        page = Cursor(
            letter=self.section_letter,
            number=self.own_pages + 1,
            content_top=self.masthead_rows if first_of_paper else 0,
            band_top=band,
            first_band=band,
        )
        return replace(self, page=page)

    def next_band(self) -> Paper:
        page = self.page
        return replace(
            self,
            page=replace(
                page,
                band_top=page.band_top + page.band_height,
                band_row=0,
                band_height=0,
                col=0,
            ),
        )

    def new_block(self) -> Paper:
        """Start a block: it fills the band from the column it is given."""
        return replace(self, page=replace(self.page, band_row=0))

    def move_col(self, span: int) -> Paper:
        """Move across the band after a block: the next block starts beside it."""
        return replace(self, page=replace(self.page, col=self.page.col + span))

    def advance(self, rows: int, *, label_rows: int = 0) -> Paper:
        """Record `rows` printed at the cursor, and commit the page."""
        page = self.page
        used = page.band_row + label_rows + rows
        page = replace(
            page,
            band_row=used,
            band_height=max(page.band_height, used),
        )
        if page.committed:
            return replace(self, page=page)
        page = replace(page, committed=True)
        return replace(
            self,
            page=page,
            pages=(*self.pages, page.ref),
            own_pages=self.own_pages + 1,
            masthead=self.masthead or page.ref,
        )


def letter_for(index: int) -> str:
    """Section letters: A..Z, then AA, AB… (the `page` CHECK allows 1-2)."""
    if index < 26:
        return chr(ord("A") + index)
    return chr(ord("A") + index // 26 - 1) + chr(ord("A") + index % 26)
