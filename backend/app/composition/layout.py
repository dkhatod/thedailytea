"""The layout solve: blocks, sizes, rows and pages (docs/composer-design.md §4, §5).

The composer used to stop once it knew *which* items an edition holds. This
module answers the next question: which cell on which page does each item
occupy. It is a pure function — no clock, no database, no browser.

**One grid row is one body-leading step.** `row_span` and `lines` both count
reserved grid rows. Compact briefs sum their shorter printed lines in pixels
before rounding to this same grid; five small-type lines need not cost five
full body rows.

The page is a 12-column grid (the one `docs/layout-and-rendering.md` already
uses). A block declares a column span; its items stack down inside that span.
Two blocks share a band when their spans fit side by side, and the band is as
tall as its tallest block — which is how a newspaper row closes.

**The solve is scored, not greedy.** A small, fixed candidate set is enumerated
in a fixed order, each candidate is laid out, and the best one wins under the
objective in `docs/composer-design.md` §5. Ties break by candidate index, so two
hosts compose the same paper.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import partial

from app.composition.page_contract import (
    BODY_PX,
    BRIEF_BODY_LINES,
    BRIEF_HEADLINE_LINES,
    BRIEF_SOURCE_ROWS,
    EDITION_PAGES_MAX,
    ENTRY_MAX_PER_PAGE,
    FIGURE_MAX_ROWS,
    FOOT_ROWS,
    GRID_COLUMNS,
    JUMP_ROWS,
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
    STRIP_ROWS,
    TEXT_COLUMNS_MIN_SPAN,
    TYPE_LADDER,
    PageContractError,
    PageSnapshot,
    PlacementRow,
    brief_headline,
    brief_text,
    check,
    figure_kind,
    image_size,
    min_reading_span,
    text_columns,
)
from app.composition.typography import TypeSpec, clip_to_lines, lines_of

# mm → px at the CSS reference resolution. Integer arithmetic after this.
_DPI = 96
_MM_PER_INCH = 25.4

# Page sizes in millimetres, portrait. The reader picks one; it is frozen into
# the edition with the rest of the geometry.
PAGE_SIZES_MM: dict[str, tuple[int, int]] = {
    "a4": (210, 297),
    "letter": (216, 279),
}

# The page's furniture and grid bounds live in `page_contract.py`, which is the
# single source of truth for them (docs/page-contract.md). They are imported
# above and re-exported here so the composer and its callers read one module.

# Objective weights, highest priority first (docs/composer-design.md §5). Each
# weight is far larger than the largest possible value of every lower goal, so
# the order is a lexicographic order in integer arithmetic.
W_FILL = 1_000_000
W_HIERARCHY = 10_000
W_RHYTHM = 100

# A story sets its body text in columns, not in one wide measure: a newspaper
# line is short enough for the eye to return. `text_columns` owns the count and
# the minimum measure that decides it; the renderer calls the same function.

# Every picture spans its story at a landscape ratio, as a newspaper prints a
# cut across the measure: the first is the plate above the text, the rest break
# the columns where they fall. A portrait source is cropped to the box, so the
# plate never letterboxes into a thin strip.
LEAD_ASPECT = (3, 2)
FRONT_PLATE_ASPECT = (3, 2)

# The paragraph gap the placed page draws between blocks (Blocks.svelte).
BLOCK_GAP_PX = 10

# One paragraph gap in column-lines: 10px against a 26px leading, rounded up.
BLOCK_GAP_UNITS = 1

# A block's role decides the type it prints, and the type decides the rows it
# costs (docs/paper-page-design.md, rule 2). The sizes are the study's: a lead
# headline at 38px on a 1.04 line, a story at 22px on 1.12, a brief at 17px on
# 1.2. A deck prints at 17px italic on a 1.34 line, a kicker and a byline take
# one row of label type each (docs/mockups/reader/newspaper-front-page.html).
DECK_PX = 17
DECK_LEADING_PX = 23
# The furniture's own heights, read off the rendered page: the kicker is a 13px
# label with a 4px margin under it, a byline is 21px, and the deck and byline
# carry an 8px margin above (`mt-2` in PlacedSheet.svelte).
FURNITURE_GAP_PX = 8
KICKER_PX = 13
KICKER_GAP_PX = 4
BYLINE_PX = 21

# At or below this span a story is set as a brief: narrow measure, small headline.
RAIL_SPAN = 4

# What a brief block opens with, above its first entry: the department name in
# the two rows the composer reserves there (docs/page-contract.md §6).
BLOCK_LABEL = "In Brief"

# Compact briefs sum their drawn pixels once, then round up to page rows.
# display.brief.compact selects the matching CSS; older editions keep their
# original drawing. The last micro line is reserved for an inside-page pointer.
BRIEF_HEADLINE_LEADING_PX = 16
BRIEF_BODY_LEADING_PX = 19
BRIEF_MICRO_LEADING_PX = 15
BRIEF_GAP_PX = 4
BRIEF_CLEARANCE_PX = 8

BLOCK_STYLES = frozenset({"lead", "story", "brief", "rail", "panel"})

# A list is set inside the column with a 20px hanging indent (`pl-5`), so its
# lines break 20px earlier than the column's own measure.
LIST_INDENT_PX = 20

# A subhead carries a row of clearance above it (`mt-3` in Blocks.svelte), so a
# story with section titles is not one long wall of type.
HEADING_GAP_UNITS = 2

PANEL_MEDIA = frozenset({"video", "audio"})


def _mm_px(mm: int) -> int:
    return round(mm * _DPI / _MM_PER_INCH)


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
    columns: int = GRID_COLUMNS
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
        """The frozen page box, so a renderer needs no page-size table.

        A4 at 96 dpi with the margins above is a fact of this build, not
        something the browser should recompute and possibly disagree with.
        """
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
                "plate_aspect": list(LEAD_ASPECT),
                # A picture prints by size class, and the renderer must draw
                # the box the composer charged (docs/page-contract.md §6).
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


# --- Inputs ----------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class BlockItem:
    """One item as the solve needs it: identity and the text to measure.

    `blocks` index the original structured body, including media and lists.
    Older test callers can still supply strings. Empty measures `text` once.
    The deck (`summary`) and `byline` print under a story's headline, so they
    are measured with it.
    """

    item_version_id: uuid.UUID
    text: str
    blocks: tuple[str | Mapping[str, object], ...] = ()
    title: str | None = None
    summary: str | None = None
    byline: str | None = None
    # The source name that prints under a brief's body, on the charged row
    # (docs/page-contract.md §4). Stories do not print it.
    source: str | None = None
    # The item's own picture (`payload.image.url`). It is the story's plate,
    # even when the body repeats it further down: the composer charges the box
    # once, on the first block, so the front page always carries a picture.
    image_url: str | None = None


@dataclass(frozen=True, slots=True)
class Block:
    """A block and the items that landed in it, in reading order.

    `media` is set for a panel: a block that groups one media kind and draws it
    as pictures, never as story text. `style` names the role the block prints at
    (lead, story, brief, rail); unauthored blocks derive it from their span.
    """

    key: str
    items: tuple[BlockItem, ...] = ()
    media: str | None = None
    style: str | None = None


@dataclass(frozen=True, slots=True)
class Section:
    """A section and its page budget.

    `pages=None` means the budget grows with the content. Authored schema-3
    layouts may only make the last section dynamic; layouts saved before schema
    3 have no page concept at all, so every migrated section grows.
    """

    key: str
    blocks: tuple[Block, ...] = ()
    pages: int | None = 1

    def __post_init__(self) -> None:
        if self.pages is not None and self.pages < 1:
            raise ValueError("page budget must be at least one, or None for dynamic")


# --- Outputs ---------------------------------------------------------------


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
class LayoutPlan:
    """A whole paper's placement, plus what found no room."""

    placements: tuple[Placement, ...] = ()
    page_count: int = 0
    dropped: tuple[uuid.UUID, ...] = ()
    candidate: str = ""


# --- Item text -------------------------------------------------------------


_TEXT_BLOCKS = frozenset({"paragraph", "heading", "quote", "code"})


def item_blocks(payload: Mapping[str, object]) -> tuple[Mapping[str, object], ...]:
    """Return the original body sequence: placement indices are body indices.

    Invalid blocks still occupy a slot so a later valid block cannot shift into
    a previous block's range. The renderer ignores them too.
    """
    body = payload.get("body")
    if not isinstance(body, list):
        return ()
    return tuple(block if isinstance(block, Mapping) else {} for block in body)


def item_text(title: str | None, payload: Mapping[str, object]) -> str:
    """The text an item prints, for measurement only (§12: never rewritten)."""
    parts = [title] if title else []
    for block in item_blocks(payload):
        text = block.get("text")
        entries = block.get("items")
        if block.get("kind") in _TEXT_BLOCKS and isinstance(text, str):
            parts.append(text)
        elif block.get("kind") == "list" and isinstance(entries, list):
            parts.extend(entry for entry in entries if isinstance(entry, str))
    return "\n".join(parts)


# --- Layout reading --------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Role:
    """The type a block prints, which is the type the composer measures."""

    title_px: int = 22
    title_leading: float = 1.12
    plate_aspect: tuple[int, int] = LEAD_ASPECT
    kicker: bool = False
    deck: bool = True
    byline: bool = True


# The closed set of roles. `story` is the default a block falls back to.
ROLES: dict[str, Role] = {
    "lead": Role(
        title_px=ROLE_TYPE_PX["lead"],
        title_leading=1.04,
        plate_aspect=FRONT_PLATE_ASPECT,
        kicker=True,
    ),
    "story": Role(title_px=ROLE_TYPE_PX["story"]),
    "brief": Role(title_px=ROLE_TYPE_PX["brief"], title_leading=1.2, deck=False, byline=False),
    "rail": Role(title_px=ROLE_TYPE_PX["rail"], title_leading=1.2, deck=False, byline=False),
    "panel": Role(title_px=ROLE_TYPE_PX["panel"], title_leading=1.2, deck=False, byline=False),
}


def role_of(style: str | None, span: int) -> Role:
    """The role a block prints at, from its authored style or its span.

    An unauthored block is a brief when it is narrow enough to be a rail entry,
    and a story otherwise. The renderer derives the same role from the layout
    frozen with the edition, so both sides set the same type.
    """
    if style in ROLES:
        return ROLES[style]
    return ROLES["brief"] if span <= RAIL_SPAN else ROLES["story"]


@dataclass(frozen=True, slots=True)
class BlockSpec:
    """A block as authored: what it takes, how much of it and how it prints."""

    key: str
    selection: Mapping[str, object] = field(default_factory=dict)
    max_items: int | None = None
    media: str | None = None
    style: str | None = None


def blocks_of(section: Mapping[str, object], schema: int) -> tuple[BlockSpec, ...]:
    """The blocks of one layout section.

    Schema 3 sections declare them. Schema 1 and 2 sections are one block each:
    that is the honest migration, because a section *was* one module, and it
    keeps an old paper laying out with the same content. A block with no
    `selection` inherits the section's.
    """
    raw = section.get("blocks")
    if schema >= 3 and isinstance(raw, list):
        specs: list[BlockSpec] = []
        for entry in raw:
            if not isinstance(entry, Mapping):
                continue
            key = entry.get("key")
            if not isinstance(key, str) or not key:
                continue
            selection = entry.get("selection")
            max_items = entry.get("max")
            style = entry.get("style")
            effective = selection if isinstance(selection, Mapping) else section
            media = effective.get("media")
            specs.append(
                BlockSpec(
                    key=key,
                    selection=effective,
                    max_items=max_items if isinstance(max_items, int) and max_items >= 0 else None,
                    media=media if isinstance(media, str) and media in PANEL_MEDIA else None,
                    style=style if isinstance(style, str) and style in BLOCK_STYLES else None,
                )
            )
        return tuple(specs)
    key = section.get("key")
    cap = section.get("cap")
    # Before schema 3 the section's own `style` was the only statement of how it
    # printed; `lead` is the one that changes type, so it carries over.
    inherited: str | None = "lead" if section.get("style") == "lead" else None
    return (
        BlockSpec(
            key=key if isinstance(key, str) and key else "main",
            selection=section,
            max_items=cap if isinstance(cap, int) and cap >= 0 else None,
            style=inherited,
        ),
    )


def pages_of(section: Mapping[str, object], schema: int) -> int | None:
    """The section's page budget. `None` means "as many as the content needs"."""
    if schema >= 3:
        pages = section.get("pages")
        if isinstance(pages, int) and pages >= 1:
            return pages
        return None
    # Before schema 3 a section flowed for as long as its content; there was no
    # page budget to honour, so the migrated budget grows.
    return None


def type_spec_from_layout(layout: Mapping[str, object]) -> TypeSpec:
    """The frozen type spec a layout asks for, with safe defaults.

    A saved layout must never make composing fail, so an unknown face or a
    nonsense size falls back to the default instead of raising. Authoring-time
    validation is where a bad spec should be refused.
    """
    raw = layout.get("type")
    if not isinstance(raw, Mapping):
        return TypeSpec()
    defaults = TypeSpec()
    family = raw.get("family")
    weight = raw.get("weight")
    size_px = raw.get("size_px")
    leading_px = raw.get("leading_px")
    column_px = raw.get("column_px")

    def _positive(value: object, fallback: int) -> int:
        return value if isinstance(value, int) and value > 0 else fallback

    try:
        return TypeSpec(
            family=family if isinstance(family, str) else defaults.family,
            weight=weight if isinstance(weight, int) else defaults.weight,
            size_px=_positive(size_px, defaults.size_px),
            leading_px=_positive(leading_px, defaults.leading_px),
            column_px=_positive(column_px, defaults.column_px),
        )
    except (ValueError, LookupError):
        return defaults


def geometry_from_layout(layout: Mapping[str, object]) -> PageGeometry:
    """The page a layout asks for, with safe defaults (see `type_spec_from_layout`)."""
    raw = layout.get("type")
    if not isinstance(raw, Mapping):
        return PageGeometry()
    page = raw.get("page")
    margins = raw.get("margin_mm")
    margin = Margins()
    if isinstance(margins, Mapping):
        values = {key: margins.get(key) for key in ("top", "right", "bottom", "left")}
        if all(isinstance(value, int) and value >= 0 for value in values.values()):
            margin = Margins(**values)  # type: ignore[arg-type]
    try:
        return PageGeometry(
            page=page if isinstance(page, str) else "a4",
            margin_mm=margin,
        )
    except ValueError:
        return PageGeometry(margin_mm=margin)


# --- Measuring -------------------------------------------------------------


def _rows_of(item: BlockItem, span: int, geometry: PageGeometry, spec: TypeSpec) -> int:
    """Rows one item needs when it is `span` columns wide. One row is one line."""
    return sum(_rows_per_block(item, span, geometry, spec))


def _column_px(block_px: int, columns: int, gutter_px: int) -> int:
    """Text width of one column inside a block that sets `columns` columns.

    The page contract's `column_px_of` owns the span arithmetic; this helper is
    the same rule at the block level, which is what the measurer already has.
    """
    if columns <= 1:
        return block_px
    return max(1, (block_px - (columns - 1) * gutter_px) // columns)


def _picture_rows(width_px: int, aspect: tuple[int, int], leading_px: int) -> int:
    """Rows a reserved picture box needs. The box keeps the source ratio."""
    wide, tall = aspect
    height = (width_px * tall + wide - 1) // wide
    return max(1, (height + leading_px - 1) // leading_px)


def _rows_per_block(
    item: BlockItem,
    span: int,
    geometry: PageGeometry,
    spec: TypeSpec,
    *,
    columns: int = 1,
    role: Role = ROLES["story"],
) -> list[int]:
    """Rows each body block needs, measured at the width it actually prints.

    Each block is measured in pixels (lines x leading plus the spacing the
    renderer draws), then converted to rows on a running total. Converting per
    block would round every paragraph up to a whole row, which over-reserves a
    page by one row per paragraph and leaves the visible gap the reader sees at
    the foot of a story.

    A picture that spans the whole measure ends the run of text above it, so the
    running total is flushed to a row boundary there: the next paragraph starts
    at the top of a row, not in the middle of the one the picture ended on
    (docs/page-contract.md §6).
    """
    block_px = geometry.span_px(span)
    if role in (ROLES["brief"], ROLES["rail"]):
        # A brief is one atomic entry, including its source and pointer. Small
        # type does not consume a 26px grid row for every 19px printed line.
        head_spec = replace(spec, column_px=block_px, size_px=role.title_px, weight=700)
        body_spec = replace(spec, column_px=block_px, size_px=role.title_px, italic=True)
        pixels = BRIEF_CLEARANCE_PX + BRIEF_GAP_PX + BRIEF_MICRO_LEADING_PX
        if item.title:
            pixels += lines_of(item.title, head_spec) * BRIEF_HEADLINE_LEADING_PX
        if item.text:
            pixels += BRIEF_GAP_PX + lines_of(item.text, body_spec) * BRIEF_BODY_LEADING_PX
        source_rows = BRIEF_SOURCE_ROWS if item.source else 0
        return [max(1, -(-pixels // spec.leading_px)) + source_rows]
    column_px = _column_px(block_px, columns, geometry.gutter_px)
    leading = spec.leading_px
    blocks = item.blocks or ((item.text,) if item.text else ())
    if not blocks:
        rows: list[int] = [1]
    else:
        rows = _measure_rows(
            blocks,
            item=item,
            geometry=geometry,
            spec=spec,
            block_px=block_px,
            column_px=column_px,
            leading=leading,
            columns=columns,
            role=role,
        )
    return rows


def _measure_rows(
    blocks: tuple[str | Mapping[str, object], ...],
    *,
    item: BlockItem,
    geometry: PageGeometry,
    spec: TypeSpec,
    block_px: int,
    column_px: int,
    leading: int,
    columns: int,
    role: Role,
) -> list[int]:
    """The rows of a body that is not empty, from the running column-line total.

    Each block is measured in pixels (lines x leading plus the spacing the
    renderer draws), then converted to rows on a running total; see
    `_rows_per_block` for why the conversion runs once, not per block.
    """
    narrow = replace(spec, column_px=column_px)
    wide = replace(spec, column_px=block_px)
    # The item's own picture is the story's plate: charged once, on the first
    # block, so a continuation does not pay for it again and part 1 always
    # carries it, wherever the matching body block falls.
    plate_url = _cover_plate(item, columns=columns, role=role)
    plate_units = 0
    if plate_url:
        plate_units = _picture_rows(block_px, role.plate_aspect, leading) * columns

    # The furniture a story prints above its columns is charged to its first
    # block, because that is the part that carries it. It is summed in pixels and
    # converted once, like the paragraphs: rounding each piece up to a whole row
    # costs a front page a row per piece. The jump line is charged by the solver,
    # which alone knows whether the story splits.
    furniture_px = 0
    if role.kicker:
        furniture_px += KICKER_PX + KICKER_GAP_PX
    if item.title:
        title_spec = replace(wide, family="source-serif-4", size_px=role.title_px, weight=700)
        title_lines = max(1, lines_of(item.title, title_spec))
        furniture_px += title_lines * round(role.title_px * role.title_leading) + FURNITURE_GAP_PX
    if role.deck and item.summary:
        deck_spec = replace(wide, size_px=DECK_PX, leading_px=DECK_LEADING_PX)
        deck_lines = max(1, lines_of(item.summary, deck_spec))
        furniture_px += deck_lines * DECK_LEADING_PX + FURNITURE_GAP_PX
    if role.byline and item.byline:
        furniture_px += BYLINE_PX + FURNITURE_GAP_PX

    # Column-lines are the unit: one line of type in one column. Text and lists
    # contribute their lines; the plate and the furniture print above the first
    # block, so they seed it. Rows come out once, from the running total.
    taken = plate_units + (-(-furniture_px // leading) * columns if furniture_px else 0)
    previous = 0
    rows: list[int] = []

    def emit(column_lines: int) -> None:
        nonlocal taken, previous
        taken += column_lines
        total = -(-taken // columns)
        rows.append(max(1, total - previous))
        previous = total

    for block in blocks:
        if isinstance(block, str):
            emit(max(1, lines_of(block, narrow)) + BLOCK_GAP_UNITS)
            continue
        kind = block.get("kind")
        text = block.get("text")
        if kind == "image":
            if plate_url is not None and block.get("url") == plate_url:
                # The body's copy of the plate: printed above the text, not in
                # the flow, so it costs no row of its own.
                emit(0)
                continue
            picture = _picture(block, measure_px=block_px, column_px=column_px, leading=leading)
            if picture.spans:
                # The text above ends on a row boundary, the picture takes
                # whole rows of its own, and the text below starts fresh.
                boundary = -(-taken // columns) * columns
                rows.append(max(0, boundary // columns - previous) + picture.rows)
                taken = boundary + picture.rows * columns
                previous = taken // columns
            else:
                # A rule or a small picture prints inside one column, at its
                # own size, so it costs its drawn height in that column.
                emit(picture.rows)
        elif kind == "quote":
            # A pull-quote prints at the body size (the ladder's body step,
            # pinned to BODY_PX so the quote does not follow the brief role
            # when that role moves) in the headline face and spans every
            # column, so it is measured wide at the size it is set, plus the
            # row its rule and margin take (Blocks.svelte: text-[17px],
            # border-l-[3px] pl-3).
            quote_spec = replace(wide, size_px=BODY_PX)
            emit(max(1, lines_of(str(text or ""), quote_spec)) * columns + columns)
        elif kind == "list":
            entries = block.get("items")
            indented = replace(narrow, column_px=max(1, column_px - LIST_INDENT_PX))
            lines = (
                max(1, sum(max(1, lines_of(str(entry), indented)) for entry in entries))
                if isinstance(entries, list)
                else 1
            )
            emit(lines + BLOCK_GAP_UNITS)
        elif kind == "heading":
            # A heading prints in the headline face at bold (Blocks.svelte), so it
            # breaks wider than the body copy it sits in, and it carries a row of
            # clearance above it.
            bold = replace(narrow, family="source-serif-4", weight=700)
            emit(max(1, lines_of(str(text or ""), bold)) + HEADING_GAP_UNITS)
        elif kind in _TEXT_BLOCKS and isinstance(text, str):
            emit(max(1, lines_of(text, narrow)) + BLOCK_GAP_UNITS)
        else:
            emit(columns)

    return rows


@dataclass(frozen=True, slots=True)
class _PrintedPicture:
    """How a body picture prints, and what it costs (docs/page-contract.md §6)."""

    kind: str
    rows: int
    spans: bool


def _picture(
    block: Mapping[str, object],
    *,
    measure_px: int,
    column_px: int,
    leading: int,
) -> _PrintedPicture:
    """The box a picture prints in, in rows, from its own source size.

    A divider is drawn as a thin line, a small picture at its own size, and a
    photograph across the whole measure. The renderer draws `display.runs`,
    which carries this answer, so it cannot draw a different box (see §6).
    """
    kind = figure_kind(block)
    size = image_size(block)
    if kind == "picture":
        if size is None:
            # No stated size: print the plate's box, bounded like any picture.
            height = min(_picture_px(measure_px, LEAD_ASPECT), FIGURE_MAX_ROWS * leading)
        else:
            width, tall = size
            height = min(_picture_px(measure_px, (width, tall)), FIGURE_MAX_ROWS * leading)
        return _PrintedPicture(kind, max(1, -(-height // leading)), True)
    if size is None:
        return _PrintedPicture(kind, 1, False)
    width, tall = size
    if kind == "rule":
        drawn = min(max(1, int(column_px * RULE_WIDTH_FRACTION)), width)
    else:
        drawn = min(width, column_px)
    height = max(1, drawn * tall // width)
    if kind == "small":
        height = min(height, SMALL_MAX_ROWS * leading)
    return _PrintedPicture(kind, max(1, -(-height // leading)), False)


def _cover_plate(item: BlockItem, *, columns: int, role: Role) -> str | None:
    """The URL of the picture that prints as the story's plate, if any.

    A cover that is really a banner or a divider (a 1100x100 mock, a
    linebreak) is not a photograph: printing it as a 3:2 plate inflates the
    very strip the writer drew thin, so the story prints no plate and the
    picture stays in the text at its own size (docs/page-contract.md §6).
    """
    if columns <= 1 or role in (ROLES["brief"], ROLES["rail"], ROLES["panel"]):
        return None
    if not item.image_url:
        return None
    for block in item.blocks or ():
        if isinstance(block, Mapping) and block.get("url") == item.image_url:
            return None if figure_kind(block) == "rule" else item.image_url
    return item.image_url


def _part_runs(
    item: BlockItem,
    start: int,
    end: int,
    *,
    span: int,
    columns: int,
    geometry: PageGeometry,
    spec: TypeSpec,
    role: Role,
) -> list[dict[str, object]]:
    """The drawing plan for one printed part (docs/page-contract.md §6).

    A part prints as runs: text in the story's columns, a spanning picture
    between them, and a rule or a small picture inside a column. The composer
    measured exactly these runs, so the renderer follows them instead of
    guessing which picture breaks the text.
    """
    blocks = item.blocks or ((item.text,) if item.text else ())
    if not blocks or end < start:
        return []
    measure_px = geometry.span_px(span)
    column_px = _column_px(measure_px, columns, geometry.gutter_px)
    leading = spec.leading_px
    show_plate = _cover_plate(item, columns=columns, role=role)
    runs: list[dict[str, object]] = []
    run_start: int | None = None
    last = min(end, len(blocks) - 1)
    for index in range(start, last + 1):
        block = blocks[index]
        if not isinstance(block, Mapping) or block.get("kind") != "image":
            if run_start is None:
                run_start = index
            continue
        if show_plate is not None and block.get("url") == show_plate:
            continue  # printed as the plate above the text
        picture = _picture(block, measure_px=measure_px, column_px=column_px, leading=leading)
        if picture.spans:
            if run_start is not None:
                runs.append({"kind": "text", "from": run_start, "to": index - 1})
                run_start = None
            runs.append({"kind": "figure", "block": index, "rows": picture.rows})
        else:
            runs.append({"kind": "inline", "block": index, "rows": picture.rows})
    if run_start is not None:
        runs.append({"kind": "text", "from": run_start, "to": last})
    return runs


def _picture_px(width_px: int, aspect: tuple[int, int]) -> int:
    """Height of a reserved picture box, keeping the source ratio."""
    wide, tall = aspect
    return (width_px * tall + wide - 1) // wide


def _fit(rows: list[int], start: int, room: int) -> tuple[int, int]:
    """How many whole blocks fit in `room` rows, and how many rows they take."""
    taken = used = 0
    for needed in rows[start:]:
        if used + needed > room:
            break
        taken += 1
        used += needed
    return taken, used


def _fit_part(rows: list[int], start: int, room: int) -> tuple[int, int, int]:
    """Fit one part of a story, and say whether it prints a jump line.

    A jump line prints when a story continues onto another page: under the last
    block of a part, or above the first block of a continuation. The solver
    cannot know before it fits the part, so it fits once and, when the part
    splits, fits again with the line's rows held back. Charging the line on
    every story would cost a row on briefs that never split.
    """
    taken, used = _fit(rows, start, room)
    if taken == 0 or (start == 0 and taken == len(rows)):
        return taken, used, 0
    taken, used = _fit(rows, start, room - JUMP_ROWS)
    return taken, used, JUMP_ROWS


def _number_parts(placements: list[Placement]) -> list[Placement]:
    """Number a story's parts and hang the jump pointers between them.

    Done once, after the whole paper is solved, because the number of parts is
    only known then. Parts are numbered per *placement*, not per item: a brief
    on the front page and the full story it points at are two units of the same
    item, and neither continues the other.
    """

    def unit_key(placement: Placement) -> tuple[uuid.UUID, str]:
        return (placement.item_version_id, placement.block_key)

    totals: dict[tuple[uuid.UUID, str], int] = {}
    for placement in placements:
        key = unit_key(placement)
        totals[key] = totals.get(key, 0) + 1
    seen: dict[tuple[uuid.UUID, str], int] = {}
    numbered: list[Placement] = []
    for placement in placements:
        key = unit_key(placement)
        index = seen.get(key, 0) + 1
        seen[key] = index
        numbered.append(replace(placement, part=index, parts=totals[key]))
    linked: list[Placement] = []
    for index, placement in enumerate(numbered):
        following = numbered[index + 1] if index + 1 < len(numbered) else None
        previous = numbered[index - 1] if index > 0 else None
        continues = (
            following.page
            if following is not None and unit_key(following) == unit_key(placement)
            else None
        )
        continued = (
            previous.page
            if previous is not None and unit_key(previous) == unit_key(placement)
            else None
        )
        linked.append(
            replace(
                placement,
                continues_on_page=continues,
                continued_from_page=continued,
            )
        )

    # A brief on the front page is a pointer: the same item prints in full
    # later in the paper, so the teaser names that page (docs/page-contract.md
    # §3). The pointer is not a continuation; the brief is still one part.
    first_full_page: dict[uuid.UUID, str] = {}
    for placement in linked:
        unit = placement.display.get("unit")
        if unit in ("lead", "story") and placement.item_version_id not in first_full_page:
            first_full_page[placement.item_version_id] = placement.page
    pointed: list[Placement] = []
    for placement in linked:
        target = first_full_page.get(placement.item_version_id)
        if (
            placement.display.get("unit") in ("brief", "rail")
            and placement.continues_on_page is None
            and target is not None
            and target != placement.page
        ):
            placement = replace(placement, continues_on_page=target)
        pointed.append(placement)
    return pointed


def _letter(index: int) -> str:
    """Section letters: A..Z, then AA, AB… (the `page` CHECK allows 1-2)."""
    if index < 26:
        return chr(ord("A") + index)
    return chr(ord("A") + index // 26 - 1) + chr(ord("A") + index % 26)


# --- Placing one candidate -------------------------------------------------


def _is_last_allowed(page_ref: str, printed: set[str]) -> bool:
    """True when `page_ref` is the last page the paper may print.

    A page already holding a placement is counted in `printed`; a page just
    opened is not yet. The ceiling is the paper's, not a section's (ADR-0019).
    """
    used = len(printed) if page_ref in printed else len(printed) + 1
    return used >= EDITION_PAGES_MAX


def _reading_unit(
    item: BlockItem,
    role: Role,
    span: int,
    geometry: PageGeometry,
    type_spec: TypeSpec,
) -> tuple[BlockItem, dict[str, object]]:
    """The item as a reading unit prints, and what the renderer must draw.

      A brief and a rail entry are *bounded*: the contract gives them a headline
    of two lines and four lines of body, set at the ladder's 13 px step in the
    italic cut of the body face, so the composer clips the text to that
    budget and measures the clipped text in the face it prints. The clipped strings travel with the
    placement (`display.brief`), which is how the renderer prints exactly what
    was charged instead of applying a second, drifting rule of its own.
    """
    if role not in (ROLES["brief"], ROLES["rail"]):
        return item, {}
    block_px = geometry.span_px(span)
    head_spec = replace(
        type_spec,
        family="source-serif-4",
        size_px=role.title_px,
        weight=700,
        column_px=block_px,
    )
    head = brief_headline(item.title or "", head_spec)
    # The body is the item's *blocks*, not `item.text`: that string starts with
    # the headline (it is the measurement text for a story), and a brief that
    # printed it would repeat its own headline under itself. The rail body
    # prints italic at the rail's 13 px step, so the clip is charged in that
    # face and size: the renderer draws the same one, and an italic advance
    # is not a roman advance (docs/in-brief-rail-design.md).
    body_text = "\n".join(
        str(block.get("text"))
        for block in item.blocks
        if isinstance(block, Mapping)
        and block.get("kind") in _TEXT_BLOCKS
        and isinstance(block.get("text"), str)
    )
    body = brief_text(
        body_text, replace(type_spec, column_px=block_px, size_px=role.title_px, italic=True)
    )
    measured = replace(
        item,
        title=head.text or None,
        summary=None,
        byline=None,
        text=body.text,
        blocks=(body.text,) if body.text else (),
    )
    brief: dict[str, object] = {
        "headline": head.text,
        "text": body.text,
        "headline_lines": head.lines,
        "body_lines": body.lines,
        "truncated": head.truncated or body.truncated,
        "compact": True,
    }
    if item.source:
        # The source line prints in the row the composer charged: the renderer
        # draws this stored string and nothing else (docs/page-contract.md §4).
        source, _ = clip_to_lines(
            item.source.upper(),
            replace(type_spec, family="inter", size_px=10, column_px=block_px),
            1,
        )
        brief["source"] = item.source if source == item.source.upper() else source
    return measured, {"brief": brief}


def role_name(role: Role) -> str:
    """The name of the reading unit a Role object stands for.

    The composer stores this on the placement, so the checker, the CLI and the
    renderer read the unit the composer measured instead of re-deriving it from
    an authored style that may not exist (the paper's opening block is a lead
    by position, not by authoring).
    """
    for name, known in ROLES.items():
        if known is role:
            return name
    return "story"


def _enforce_contract(
    plan: LayoutPlan,
    *,
    sections: Sequence[Section],
    geometry: PageGeometry,
    type_spec: TypeSpec,
) -> None:
    """Refuse a plan that breaks the page contract (docs/page-contract.md).

    The composer does not hope a page is legal: it builds the same snapshot the
    conformance check reads and raises if any bound is broken. A violation here
    is a composer bug, not a reader's problem.
    """
    rows = [
        PlacementRow(
            item=str(placement.item_version_id),
            section=placement.section_key,
            block=placement.block_key,
            page=placement.page,
            row=placement.row,
            col=placement.col,
            span=placement.col_span,
            rows=placement.row_span,
            part=placement.part,
            parts=placement.parts,
            role=(
                "tile" if placement.role == "tile" else str(placement.display.get("unit", "story"))
            ),
        )
        for placement in plan.placements
    ]
    snapshot = PageSnapshot(
        rows=tuple(rows),
        page_count=plan.page_count,
        rows_per_page=geometry.rows_per_page(type_spec.leading_px),
        section_pages={section.key: section.pages for section in sections},
        columns=geometry.columns,
        content_width_px=geometry.content_width_px,
        gutter_px=geometry.gutter_px,
    )
    errors = tuple(v for v in check(snapshot, type_spec=type_spec) if v.severity == "error")
    if errors:
        raise PageContractError(errors)


@dataclass(slots=True)
class _Sheet:
    """One printed sheet, and how far its band has filled."""

    letter: str
    number: int = 1
    band_top: int = SECTION_BAND_ROWS
    band_height: int = 0
    col: int = 0
    band_closed: bool = False
    label_rows: int = 0

    @property
    def ref(self) -> str:
        return f"{self.letter}{self.number}"

    def next_band(self) -> None:
        """Close this band and start the next one from column 0."""
        self.band_top += self.band_height
        self.band_height = 0
        self.col = 0
        self.band_closed = False


@dataclass(slots=True)
class _Part:
    """One part of a story that still needs a page of its own."""

    item: BlockItem
    section_key: str
    block_key: str
    col: int
    span: int
    rows: list[int]
    cursor: int
    role: Role
    block_start: int
    display: Mapping[str, object] = field(default_factory=dict)


@dataclass
class _PlaceState:
    """The paper's running account, shared by the placement loops below.

    The loops mutate one state object instead of threading the same lists and
    counters through every call. Rebound, not mutated: `placements` and
    `pages` are replaced on retraction, so callers read them through the
    state, never from a copy of the reference.
    """

    placements: list[Placement] = field(default_factory=list)
    pages: set[str] = field(default_factory=set)
    dropped: list[uuid.UUID] = field(default_factory=list)
    sheet: _Sheet | None = None
    paper_sheet: str | None = None
    printed: int = 0  # sections that printed: what names a sheet's letter
    own_pages: int = 0  # pages the current section has opened

    def next_page(self, section_letter: str) -> _Sheet:
        """Leave this sheet for the section's own next page.

        Only a section's first page carries its band; a later page starts at
        the top, because the story that continues owns it.
        """
        self.own_pages += 1
        return _Sheet(
            letter=section_letter,
            number=self.own_pages,
            band_top=SECTION_BAND_ROWS if self.own_pages == 1 else 0,
        )


def _drain_parts(
    parts: Sequence[_Part],
    *,
    placements: list[Placement],
    pages: set[str],
    sheet: _Sheet,
    next_page: Callable[[], _Sheet],
    geometry: PageGeometry,
    type_spec: TypeSpec,
    leading: int,
    max_rows: int,
) -> tuple[list[Placement], set[str], _Sheet, list[uuid.UUID]]:
    """Print each deferred part on the pages it needs (ADR-0019).

    A story finishes inside the paper: the tail takes the next page of its
    section, at the full width, and keeps taking pages until the text ends. The
    only bound is the paper's ceiling; there a part is cut and the foot line
    says so.
    """
    dropped: list[uuid.UUID] = []
    for part in parts:
        block_rows = 0
        page_open = False
        last_page = False
        while part.cursor < len(part.rows):
            if not page_open:
                if len(pages) >= EDITION_PAGES_MAX:
                    break
                sheet = next_page()
                block_rows = 0
                sheet.col = 0
                page_open = True
                last_page = _is_last_allowed(sheet.ref, pages)
            page_ref = sheet.ref
            capacity = geometry.page_rows(leading, masthead=False)
            room = capacity - (sheet.band_top + block_rows)
            taken, used, jump = _fit_part(part.rows, part.cursor, room)
            truncated = False
            if last_page and taken < len(part.rows) - part.cursor:
                taken, used = _fit(part.rows, part.cursor, max(0, room - FOOT_ROWS))
                if taken:
                    jump = FOOT_ROWS
                    truncated = True
            if taken == 0:
                if part.rows[part.cursor] > max_rows:
                    placements = [
                        p
                        for p in placements
                        if (p.item_version_id, p.block_key)
                        != (part.item.item_version_id, part.block_key)
                    ]
                    dropped.append(part.item.item_version_id)
                    page_open = False
                    break
                if last_page:
                    break
                page_open = False
                continue
            placements.append(
                Placement(
                    item_version_id=part.item.item_version_id,
                    section_key=part.section_key,
                    block_key=part.block_key,
                    page=page_ref,
                    row=sheet.band_top + block_rows,
                    col=0,
                    col_span=part.span,
                    row_span=used + jump,
                    lines=used + jump,
                    block_start=part.cursor,
                    block_end=part.cursor + taken - 1,
                    display={
                        **part.display,
                        "unit": role_name(part.role),
                        "plate": _cover_plate(
                            part.item, columns=text_columns(part.span), role=part.role
                        )
                        is not None,
                        "runs": _part_runs(
                            part.item,
                            part.cursor,
                            part.cursor + taken - 1,
                            span=part.span,
                            columns=text_columns(part.span),
                            geometry=geometry,
                            spec=type_spec,
                            role=part.role,
                        ),
                        **({"truncated": True} if truncated else {}),
                    },
                )
            )
            pages.add(page_ref)
            part.cursor += taken
            block_rows += used + jump
            sheet.band_height = max(sheet.band_height, block_rows)
            if truncated:
                part.cursor = len(part.rows)
                break
    return placements, pages, sheet, dropped


def _start_section(state: _PlaceState, letter: str) -> _Sheet:
    """Open the sheet the section prints on.

    A sheet is a sheet: when a section ends a page a few rows short, the next
    section starts *there* rather than opening a fresh page with a hole above
    it (ADR-0018). A section that starts below another one prints a two-row
    label where its band would be and keeps the sheet's letter; its own next
    page takes its own letter and number.
    """
    state.printed += 1
    state.own_pages = 0 if state.sheet is not None else 1
    if state.sheet is None:
        # The paper's first page carries the nameplate, not a section band:
        # the nameplate already names the paper, and the lead's kicker names
        # the department. Reserving both costs four rows for one fact.
        first_of_paper = state.paper_sheet is None
        sheet = _Sheet(
            letter=letter,
            number=state.own_pages,
            band_top=0 if first_of_paper else SECTION_BAND_ROWS,
        )
        state.sheet = sheet
        if first_of_paper:
            # The ref of the paper's first printed page: the only page with a
            # nameplate. Set when the first section opens its first sheet, so a
            # page that could not hold a block still does not hand the
            # nameplate to the next one (and leave the paper with no first
            # page).
            state.paper_sheet = sheet.ref
    else:
        # Continue below whatever the previous section left on this sheet.
        sheet = state.sheet
        sheet.next_band()
        # A section that starts below another one needs a label, so the reader
        # knows the department changed mid-sheet.
        sheet.label_rows = SHARED_LABEL_ROWS
        sheet.band_top += SHARED_LABEL_ROWS
    return sheet


def _place_panel(
    block: Block,
    span: int,
    sheet: _Sheet,
    *,
    section: Section,
    state: _PlaceState,
    letter: str,
    geometry: PageGeometry,
    leading: int,
    masthead: bool,
) -> _Sheet:
    """Print a media panel across the sheet, one panel page at a time.

    A block's room is what its own band leaves: siblings beside it in the same
    band stand in other columns. The panel continues whole on the next page,
    header and all: a tile is never cut in half (ADR-0017).
    """
    across = 3 if span >= 9 else 2
    tile_span = max(1, span // across)
    ratio = LEAD_ASPECT if block.media == "video" else (1, 1)
    tile_rows = _picture_rows(geometry.span_px(tile_span), ratio, leading)
    items = list(block.items)
    index = 0
    block_rows = 0
    while index < len(items):
        page_ref = sheet.ref
        with_masthead = masthead and page_ref == state.paper_sheet
        capacity = geometry.page_rows(leading, masthead=with_masthead)
        room = capacity - (sheet.band_top + block_rows)
        fits = (room - PANEL_HEADER_ROWS - PANEL_FOOTER_ROWS) // tile_rows
        if fits < 1:
            if len(state.pages) >= EDITION_PAGES_MAX:
                # The paper is at its ceiling: the remaining tiles have no page,
                # so they are cut, not printed.
                state.dropped.extend(t.item_version_id for t in items[index:])
                break
            sheet = state.next_page(letter)
            block_rows = 0
            continue
        take = min(len(items) - index, fits * across)
        for offset, tile in enumerate(items[index : index + take]):
            grid_row, grid_col = divmod(offset, across)
            state.placements.append(
                Placement(
                    item_version_id=tile.item_version_id,
                    section_key=section.key,
                    block_key=block.key,
                    page=page_ref,
                    row=sheet.band_top
                    + block_rows
                    + PANEL_HEADER_ROWS
                    + grid_row * tile_rows
                    + (MASTHEAD_ROWS if with_masthead else 0),
                    col=sheet.col + grid_col * tile_span,
                    col_span=tile_span,
                    row_span=tile_rows,
                    lines=tile_rows,
                    role="tile",
                )
            )
        state.pages.add(page_ref)
        index += take
        rows_taken = (take + across - 1) // across
        block_rows += PANEL_HEADER_ROWS + rows_taken * tile_rows
        if index >= len(items):
            block_rows += PANEL_FOOTER_ROWS
        sheet.band_height = max(sheet.band_height, block_rows)
        if index < len(items):
            if len(state.pages) >= EDITION_PAGES_MAX:
                # The paper is at its ceiling: the remaining tiles have no page,
                # so they are cut, not printed.
                state.dropped.extend(t.item_version_id for t in items[index:])
                break
            # The panel continues whole on the next page, header and all: a
            # tile is never cut in half (ADR-0017). A fresh page starts empty,
            # so the row accumulator resets with it.
            sheet = state.next_page(letter)
            block_rows = 0
    return sheet


def _place_story(
    block: Block,
    *,
    span: int,
    role: Role,
    sheet: _Sheet,
    section: Section,
    state: _PlaceState,
    letter: str,
    deferred: list[_Part],
    geometry: PageGeometry,
    type_spec: TypeSpec,
    leading: int,
    max_rows: int,
    masthead: bool,
    first_block: bool,
) -> tuple[_Sheet, list[_Part]]:
    """Print a text block's items, one reading unit at a time.

    A brief and a pointer are atomic: one block, one part. A story may print
    one page and one jump; the rest is appended to `deferred` for the section
    drain, and a preceding item's tail is drained before the next item starts,
    so a newspaper never interleaves two stories page by page (ADR-0019).
    Returns the open sheet and the updated deferred list.
    """

    def next_page() -> _Sheet:
        return state.next_page(letter)

    columns = text_columns(span)
    block_rows = 0
    for item_index, item in enumerate(block.items):
        # The lead is one item: the one that opens the paper. Its
        # siblings in the same block print as ordinary stories.
        item_role = role if not (role is ROLES["lead"] and item_index > 0) else ROLES["story"]
        measured, display = _reading_unit(item, item_role, span, geometry, type_spec)
        # Everything the item may change, so a retraction gives it all back:
        # the sheet, the page counter, and the parts it already printed.
        snapshot = (
            replace(sheet),
            state.own_pages,
            block_rows,
            len(state.placements),
            len(state.pages),
        )
        rows = _rows_per_block(measured, span, geometry, type_spec, columns=columns, role=item_role)
        # A continuation takes the full page width, from the first
        # column: the page it lands on is the story's alone, and a wider
        # column is the measure a floated cut needs beside it to read.
        cont_span = max(span, geometry.columns)
        cont_columns = text_columns(cont_span)
        waiting = [part for part in deferred if part.block_key == block.key]
        if waiting:
            # The previous item in this block ran onto another page. A block
            # beside it still shares the band: that tail waits for the section
            # drain.
            deferred = [part for part in deferred if part.block_key != block.key]
            state.placements, state.pages, sheet, tail_dropped = _drain_parts(
                waiting,
                placements=state.placements,
                pages=state.pages,
                sheet=sheet,
                next_page=next_page,
                geometry=geometry,
                type_spec=type_spec,
                leading=leading,
                max_rows=max_rows,
            )
            state.dropped.extend(tail_dropped)
            block_rows = 0
            if len(state.pages) >= EDITION_PAGES_MAX:
                # The previous item's tail consumed the paper's ceiling: the
                # drain stopped at the last page, so there is no page left for
                # this item. It is cut, not printed; the tail's foot line says
                # where the rest went. Opening a page here would overflow the
                # ceiling and fail the contract.
                state.dropped.append(item.item_version_id)
                continue
            sheet = state.next_page(letter)
            sheet.col = 0
        cont_rows = (
            rows
            if cont_span == span
            else _rows_per_block(
                measured,
                cont_span,
                geometry,
                type_spec,
                columns=cont_columns,
                role=item_role,
            )
        )
        cursor = 0
        while cursor < len(rows):
            page_ref = sheet.ref
            with_masthead = masthead and page_ref == state.paper_sheet
            capacity = geometry.page_rows(leading, masthead=with_masthead)
            # Name the brief group at its start and on each sheet it spills
            # onto. Section furniture can replace this label only when the
            # brief itself opens the section, not when a lead precedes it.
            label_rows = (
                SHARED_LABEL_ROWS
                if (
                    cursor == 0
                    and (item_index == 0 or block_rows == 0)
                    and role in (ROLES["brief"], ROLES["rail"])
                    and (not first_block or (sheet.band_top == 0 and sheet.label_rows == 0))
                )
                else 0
            )
            room = capacity - (sheet.band_top + block_rows + label_rows)
            part_span, part_rows = (span, rows) if cursor == 0 else (cont_span, cont_rows)
            # A brief and a pointer are atomic: one block, one part. A
            # story may print one page and one jump; the jump is the
            # drain's job below, because it needs the next sheet.
            taken, used, jump = _fit_part(part_rows, cursor, room)
            if taken == 0:
                if part_rows[cursor] > max_rows or _is_last_allowed(page_ref, state.pages):
                    # A whole block cannot fit, or the paper has reached
                    # its ceiling: retract every part of this unit,
                    # including any earlier page. Another block may print
                    # the same item (a teaser and its full story), so the
                    # block is part of the identity.
                    state.placements = [
                        p
                        for p in state.placements
                        if (p.item_version_id, p.block_key) != (item.item_version_id, block.key)
                    ]
                    state.dropped.append(item.item_version_id)
                    sheet, own_pages, block_rows, keep_placements, keep_pages = snapshot
                    state.own_pages = own_pages
                    del state.placements[keep_placements:]
                    state.pages = set(sorted(state.pages)[:keep_pages])
                    break
                sheet = state.next_page(letter)
                block_rows = 0
                continue

            state.placements.append(
                Placement(
                    item_version_id=item.item_version_id,
                    section_key=section.key,
                    block_key=block.key,
                    page=page_ref,
                    row=sheet.band_top
                    + block_rows
                    + label_rows
                    + (MASTHEAD_ROWS if with_masthead else 0),
                    # A continuation starts at column 0 and takes the
                    # full width; the contract refuses anything else.
                    col=0 if cursor > 0 else sheet.col,
                    col_span=part_span,
                    row_span=used + jump,
                    lines=used + jump,
                    block_start=cursor,
                    block_end=cursor + taken - 1,
                    # The reading unit travels in `display`: the `role`
                    # column is the drawing role the schema allows
                    # (main, filler, pull_quote), not the unit.
                    display={
                        **display,
                        **({"label": BLOCK_LABEL} if label_rows else {}),
                        "unit": role_name(item_role),
                        "plate": _cover_plate(measured, columns=columns, role=item_role)
                        is not None,
                        "runs": _part_runs(
                            measured,
                            cursor,
                            cursor + taken - 1,
                            span=span,
                            columns=columns,
                            geometry=geometry,
                            spec=type_spec,
                            role=item_role,
                        ),
                    },
                )
            )
            state.pages.add(page_ref)
            cursor += taken
            block_rows += label_rows + used + jump
            sheet.band_height = max(sheet.band_height, block_rows)
            if cursor < len(rows):
                # The rest of this story needs pages of its own. It runs
                # before the next item that needs a fresh page (see the
                # top of the item loop), so one story finishes before
                # the next one starts; a block still shares a band with
                # the block beside it.
                deferred.append(
                    _Part(
                        item=measured,
                        section_key=section.key,
                        block_key=block.key,
                        col=0,
                        # The part that needs a page is a continuation, so
                        # it prints at the continuation span.
                        span=cont_span,
                        rows=cont_rows,
                        cursor=cursor,
                        role=item_role,
                        block_start=cursor,
                        display=dict(display),
                    )
                )
                break
    return sheet, deferred


def place(
    *,
    sections: Sequence[Section],
    geometry: PageGeometry,
    type_spec: TypeSpec,
    spans: Sequence[Sequence[int]],
    masthead: bool = True,
) -> LayoutPlan:
    """Lay a paper out for one explicit column-span assignment.

    Kept separate from `solve` so the grid mechanics can be tested directly,
    without depending on which arrangement the objective happens to prefer.
    This function is the paper's walk, one section at a time on the sheet the
    previous one left; the loops themselves live in `_start_section`,
    `_place_panel` and `_place_story`.
    """
    if len(spans) != len(sections):
        raise ValueError("one span pattern per section is required")

    leading = type_spec.leading_px
    max_rows = geometry.rows_per_page(leading)
    # No reading unit is set below the contract's minimum measure. An authored
    # span that would be narrower is widened to the first that holds it.
    narrowest = min_reading_span(
        type_spec,
        content_width_px=geometry.content_width_px,
        columns=geometry.columns,
        gutter_px=geometry.gutter_px,
    )
    state = _PlaceState()

    for section_index, section in enumerate(sections):
        pattern = spans[section_index]
        if len(pattern) != len(section.blocks):
            raise ValueError(f"section {section.key!r}: one span per block is required")

        if not any(block.items for block in section.blocks):
            # Nothing to print: leave the sheet where it is for the next section
            # rather than charging it for a band nobody sees.
            continue

        letter = _letter(state.printed)
        sheet = _start_section(state, letter)
        deferred: list[_Part] = []

        for block_index, (block, authored_span) in enumerate(
            zip(section.blocks, pattern, strict=True)
        ):
            if not block.items:
                continue
            span = max(authored_span, narrowest)
            opens_paper = section_index == 0 and block_index == 0
            style = block.style or ("lead" if opens_paper else None)
            role = role_of(style, span)
            if sheet.band_closed or sheet.col + span > geometry.columns:
                sheet.next_band()
            if block.media in PANEL_MEDIA:
                sheet = _place_panel(
                    block,
                    span,
                    sheet,
                    section=section,
                    state=state,
                    letter=letter,
                    geometry=geometry,
                    leading=leading,
                    masthead=masthead,
                )
            else:
                sheet, deferred = _place_story(
                    block,
                    span=span,
                    role=role,
                    sheet=sheet,
                    section=section,
                    state=state,
                    letter=letter,
                    deferred=deferred,
                    geometry=geometry,
                    type_spec=type_spec,
                    leading=leading,
                    max_rows=max_rows,
                    masthead=masthead,
                    first_block=not any(b.items for b in section.blocks[:block_index]),
                )
            sheet.col += span

        if deferred:
            state.placements, state.pages, sheet, tail_dropped = _drain_parts(
                deferred,
                placements=state.placements,
                pages=state.pages,
                sheet=sheet,
                next_page=partial(state.next_page, letter),
                geometry=geometry,
                type_spec=type_spec,
                leading=leading,
                max_rows=max_rows,
            )
            state.dropped.extend(tail_dropped)
        state.sheet = sheet

    plan = LayoutPlan(
        placements=tuple(_number_parts(state.placements)),
        page_count=len(state.pages),
        dropped=tuple(state.dropped),
    )
    _enforce_contract(
        plan,
        sections=sections,
        geometry=geometry,
        type_spec=type_spec,
    )
    return plan


# --- Candidates and scoring ------------------------------------------------


def _candidates(block_count: int) -> tuple[tuple[str, tuple[int, ...]], ...]:
    """The fixed arrangement set, in fixed order (docs/composer-design.md §18).

    Index 0 is the plain stack, so "no cleverness" is the default that a tie
    falls back to. The rest put the lead block beside a smaller one, or turn
    later blocks into columns.
    """
    stack = ("stack", (GRID_COLUMNS,) * block_count)
    if block_count < 2:
        return (stack,)
    return (
        stack,
        ("lead_side", (8, 4) + (GRID_COLUMNS,) * (block_count - 2)),
        ("lead_side_then_two_up", (8, 4) + (6,) * (block_count - 2)),
        ("lead_side_then_three_up", (8, 4) + (4,) * (block_count - 2)),
        ("two_up", (GRID_COLUMNS,) + (6,) * (block_count - 1)),
        ("three_up", (GRID_COLUMNS,) + (4,) * (block_count - 1)),
    )


def _honours_roles(section: Section, pattern: Sequence[int]) -> bool:
    """Whether an arrangement gives every block a span its role allows."""
    if (
        len(section.blocks) >= 2
        and section.blocks[0].items
        and section.blocks[0].style in (None, "lead")
        and section.blocks[1].items
        and section.blocks[1].style in ("brief", "rail")
        and tuple(pattern[:2]) != (GRID_COLUMNS - RAIL_SPAN, RAIL_SPAN)
    ):
        # A lead plus an authored rail is a layout promise, not a soft fill
        # preference. Otherwise (12,4) wins by pushing the rail toward the foot
        # while leaving two-thirds of the page beside it empty.
        return False
    for block, span in zip(section.blocks, pattern, strict=False):
        if block.style in ("brief", "rail") and span > RAIL_SPAN:
            return False
    return True


@dataclass(frozen=True, slots=True)
class _SectionShape:
    """What a score needs to know about the blocks it judged."""

    order: tuple[str, ...]
    area: Mapping[str, int]
    size: Mapping[str, tuple[int, int]]


def _shape(placements: Sequence[Placement]) -> _SectionShape:
    order: list[str] = []
    area: dict[str, int] = {}
    size: dict[str, tuple[int, int]] = {}
    for placement in placements:
        if placement.block_key not in area:
            order.append(placement.block_key)
            area[placement.block_key] = 0
            size[placement.block_key] = (placement.col_span, 0)
        area[placement.block_key] += placement.row_span * placement.col_span
        span, rows = size[placement.block_key]
        size[placement.block_key] = (span, rows + placement.row_span)
    return _SectionShape(order=tuple(order), area=area, size=size)


def _score(
    placements: Sequence[Placement],
    *,
    geometry: PageGeometry,
    type_spec: TypeSpec,
) -> int:
    """Lower is better. Weights make the soft goals lexicographic.

    `row` is a page row, so every page's capacity is the same number here: the
    masthead already costs the pages that carry it their rows.
    """
    if not placements:
        return 0
    leading = type_spec.leading_px
    capacity = geometry.rows_per_page(leading)
    bottoms: dict[str, int] = {}
    for placement in placements:
        bottom = placement.row + placement.row_span
        bottoms[placement.page] = max(bottoms.get(placement.page, 0), bottom)

    fill = 0
    for bottom in bottoms.values():
        fill += max(0, capacity - bottom - STRIP_ROWS)

    shape = _shape(placements)
    hierarchy = sum(
        max(0, shape.area[shape.order[i]] - shape.area[shape.order[i - 1]])
        for i in range(1, len(shape.order))
    )
    rhythm = sum(
        1
        for i in range(1, len(shape.order))
        if shape.size[shape.order[i]] == shape.size[shape.order[i - 1]]
    )
    return W_FILL * fill + W_HIERARCHY * hierarchy + W_RHYTHM * rhythm


def solve(
    *,
    sections: Sequence[Section],
    geometry: PageGeometry,
    type_spec: TypeSpec,
    masthead: bool = True,
) -> LayoutPlan:
    """The best arrangement of the candidate set (docs/composer-design.md §5).

    Sections are independent: each owns its pages and its budget, so the best
    arrangement of one section depends on no other. The masthead is the single
    cross-section fact, and it belongs to whichever section prints first.

    Keeping content outranks a prettier page: a candidate that drops items only
    wins when every candidate drops some. Slice 5 replaces dropping with
    shrink-by-priority, so this rule disappears rather than becoming permanent.
    """
    best_spans: list[list[int]] = [[GRID_COLUMNS] * len(s.blocks) for s in sections]
    names: list[str] = []
    for index, section in enumerate(sections):
        best: tuple[int, int, int] | None = None
        best_pattern: tuple[int, ...] = tuple(best_spans[index])
        best_name = "stack"
        for candidate_index, (name, pattern) in enumerate(_candidates(len(section.blocks))):
            if not _honours_roles(section, pattern):
                # A block authored as a brief or a rail keeps a narrow column: a
                # rail is something beside a story, not a full-width band.
                continue
            spans = [list(row) for row in best_spans]
            spans[index] = list(pattern)
            plan = place(
                sections=sections,
                geometry=geometry,
                type_spec=type_spec,
                spans=spans,
                masthead=masthead,
            )
            mine = [p for p in plan.placements if p.section_key == section.key]
            score = _score(mine, geometry=geometry, type_spec=type_spec)
            key = (len(plan.dropped), score, candidate_index)
            if best is None or key < best:
                best = key
                best_pattern = tuple(pattern)
                best_name = name
        best_spans[index] = list(best_pattern)
        names.append(best_name)

    final = place(
        sections=sections,
        geometry=geometry,
        type_spec=type_spec,
        spans=best_spans,
        masthead=masthead,
    )
    return replace(final, candidate=",".join(names))
