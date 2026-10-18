"""The layout solve: blocks, sizes, rows and pages (docs/composer-design.md §4, §5).

The composer used to stop once it knew *which* items an edition holds. This
module answers the next question: which cell on which page does each item
occupy. It is a pure function — no clock, no database, no browser.

**One grid row is one line of type.** That single decision makes the database,
the solver and the renderer agree about height: `row_span` and `lines` are the
same measurement, and a block that measures five lines covers five rows.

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
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

from app.composition.typography import TypeSpec, lines_of

# mm → px at the CSS reference resolution. Integer arithmetic after this.
_DPI = 96
_MM_PER_INCH = 25.4

GRID_COLUMNS = 12

# Page sizes in millimetres, portrait. The reader picks one; it is frozen into
# the edition with the rest of the geometry.
PAGE_SIZES_MM: dict[str, tuple[int, int]] = {
    "a4": (210, 297),
    "letter": (216, 279),
}

# The masthead is drawn on the first page of the paper, so that page holds
# fewer rows. It is not a block: it belongs to the paper, not to a section.
MASTHEAD_ROWS = 6

# Rows reserved at the top of a section's first page for its band: the letter, the
# section name and the rule above the text (docs/reader-design.md §8). The composer
# reserves them so the section is printed on the page, not drawn over it, and
# existing editions simply carry no band.
SECTION_BAND_ROWS = 4

# Rows kept free at the bottom of every page for filler (slice 6). The soft
# bottom: a page that ends 3-6 lines short is finished, not ragged.
STRIP_ROWS = 4

# Objective weights, highest priority first (docs/composer-design.md §5). Each
# weight is far larger than the largest possible value of every lower goal, so
# the order is a lexicographic order in integer arithmetic.
W_FILL = 1_000_000
W_HIERARCHY = 10_000
W_RHYTHM = 100


def _mm_px(mm: int) -> int:
    return round(mm * _DPI / _MM_PER_INCH)


@dataclass(frozen=True, slots=True)
class Margins:
    """Page margins in millimetres."""

    top: int = 18
    right: int = 16
    bottom: int = 18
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
        }


# --- Inputs ----------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class BlockItem:
    """One item as the solve needs it: identity and the text to measure.

    `blocks` are the body blocks, in order, one string each. They are what a
    continuation indexes, so a split lands on a block boundary and never
    mid-paragraph. Empty means "measure `text` as one block".
    """

    item_version_id: uuid.UUID
    text: str
    blocks: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Block:
    """A block and the items that landed in it, in reading order."""

    key: str
    items: tuple[BlockItem, ...] = ()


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


@dataclass(frozen=True, slots=True)
class LayoutPlan:
    """A whole paper's placement, plus what found no room."""

    placements: tuple[Placement, ...] = ()
    page_count: int = 0
    dropped: tuple[uuid.UUID, ...] = ()
    candidate: str = ""


# --- Item text -------------------------------------------------------------


_TEXT_BLOCKS = frozenset({"paragraph", "heading", "quote", "code"})


def item_blocks(payload: Mapping[str, object]) -> tuple[str, ...]:
    """The body blocks an item prints, one string per block boundary (§12).

    Body blocks arrive as ADR-0010's closed set. Images contribute no text;
    their height needs stored dimensions and comes with the media slice. A
    malformed payload measures what it has and never raises: a broken item must
    not stop the paper.

    These are the blocks a placement's `block_start`/`block_end` index. The
    title is not one of them: it prints once, with the first part, and a
    continuation that counted it would show it twice.
    """
    parts: list[str] = []
    body = payload.get("body")
    if isinstance(body, list):
        for block in body:
            if not isinstance(block, Mapping):
                continue
            kind = block.get("kind")
            if kind in _TEXT_BLOCKS:
                text = block.get("text")
                if isinstance(text, str) and text:
                    parts.append(text)
            elif kind == "list":
                items = block.get("items")
                if isinstance(items, list):
                    parts.extend(entry for entry in items if isinstance(entry, str) and entry)
    return tuple(parts)


def item_text(title: str | None, payload: Mapping[str, object]) -> str:
    """The text an item prints, for measurement only (§12: never rewritten)."""
    parts = ([title] if title else []) + list(item_blocks(payload))
    return "\n".join(parts)


# --- Layout reading --------------------------------------------------------


@dataclass(frozen=True, slots=True)
class BlockSpec:
    """A block as authored: what it takes and how much of it."""

    key: str
    selection: Mapping[str, object] = field(default_factory=dict)
    max_items: int | None = None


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
            specs.append(
                BlockSpec(
                    key=key,
                    selection=selection if isinstance(selection, Mapping) else section,
                    max_items=max_items if isinstance(max_items, int) and max_items >= 0 else None,
                )
            )
        return tuple(specs)
    key = section.get("key")
    cap = section.get("cap")
    return (
        BlockSpec(
            key=key if isinstance(key, str) and key else "main",
            selection=section,
            max_items=cap if isinstance(cap, int) and cap >= 0 else None,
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


def _rows_per_block(
    item: BlockItem, span: int, geometry: PageGeometry, spec: TypeSpec
) -> list[int]:
    """Rows each body block needs. The split point can only be a block boundary."""
    widths = replace(spec, column_px=geometry.span_px(span))
    texts = item.blocks or ((item.text,) if item.text else ())
    if not texts:
        return [1]
    return [max(1, lines_of(text, widths)) for text in texts]


def _fit(rows: list[int], start: int, room: int) -> tuple[int, int]:
    """How many whole blocks fit in `room` rows, and how many rows they take."""
    taken = used = 0
    for needed in rows[start:]:
        if used + needed > room:
            break
        taken += 1
        used += needed
    return taken, used


def _number_parts(placements: list[Placement]) -> list[Placement]:
    """Number a story's parts and hang the jump pointers between them.

    Done once, after the whole paper is solved, because the number of parts is
    only known then.
    """
    totals: dict[uuid.UUID, int] = {}
    for placement in placements:
        totals[placement.item_version_id] = totals.get(placement.item_version_id, 0) + 1
    seen: dict[uuid.UUID, int] = {}
    numbered: list[Placement] = []
    for placement in placements:
        index = seen.get(placement.item_version_id, 0) + 1
        seen[placement.item_version_id] = index
        numbered.append(replace(placement, part=index, parts=totals[placement.item_version_id]))
    linked: list[Placement] = []
    for index, placement in enumerate(numbered):
        following = numbered[index + 1] if index + 1 < len(numbered) else None
        previous = numbered[index - 1] if index > 0 else None
        continues = (
            following.page
            if following is not None
            and following.item_version_id == placement.item_version_id
            else None
        )
        continued = (
            previous.page
            if previous is not None
            and previous.item_version_id == placement.item_version_id
            else None
        )
        linked.append(
            replace(
                placement,
                continues_on_page=continues,
                continued_from_page=continued,
            )
        )
    return linked


def _letter(index: int) -> str:
    """Section letters: A..Z, then AA, AB… (the `page` CHECK allows 1-2)."""
    if index < 26:
        return chr(ord("A") + index)
    return chr(ord("A") + index // 26 - 1) + chr(ord("A") + index % 26)


# --- Placing one candidate -------------------------------------------------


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
    """
    if len(spans) != len(sections):
        raise ValueError("one span pattern per section is required")

    leading = type_spec.leading_px
    max_rows = geometry.rows_per_page(leading)
    placements: list[Placement] = []
    dropped: list[uuid.UUID] = []
    page_count = 0
    paper_started = False
    masthead_page: str | None = None

    for section_index, section in enumerate(sections):
        pattern = spans[section_index]
        if len(pattern) != len(section.blocks):
            raise ValueError(f"section {section.key!r}: one span per block is required")

        letter = _letter(section_index)
        page_no = 1
        # The section's first page keeps its band; later pages start at the top.
        band_top = SECTION_BAND_ROWS
        band_height = 0
        col = 0
        band_closed = False
        placed_any = False

        for block, span in zip(section.blocks, pattern, strict=True):
            if not block.items:
                continue
            if band_closed or col + span > geometry.columns:
                # Either the previous block continued onto another page (it owns
                # its band) or this block is too wide for what is left: begin a
                # new band below the current one.
                band_top += band_height
                band_height = 0
                col = 0
                band_closed = False

            block_rows = 0
            for item in block.items:
                rows = _rows_per_block(item, span, geometry, type_spec)
                cursor = 0
                while cursor < len(rows):
                    page_ref = f"{letter}{page_no}"
                    # The masthead is drawn once, on the first page of the
                    # paper, and that page holds fewer rows for as long as the
                    # section keeps filling it.
                    with_masthead = masthead and (
                        (masthead_page is None and not paper_started) or page_ref == masthead_page
                    )
                    capacity = geometry.page_rows(leading, masthead=with_masthead)
                    room = capacity - (band_top + max(band_height, block_rows))
                    taken, used = _fit(rows, cursor, room)
                    if taken == 0:
                        if rows[cursor] > max_rows:
                            # One body block taller than a whole page. A split
                            # can only land on a block boundary, and clipping
                            # rewrites the text (ADR-0010), so the item is
                            # reported rather than printed wrong.
                            if cursor == 0:
                                dropped.append(item.item_version_id)
                            break
                        if section.pages is not None and page_no >= section.pages:
                            if cursor == 0:
                                dropped.append(item.item_version_id)
                            break
                        else:
                            page_no += 1
                            band_top = band_height = block_rows = 0
                            band_closed = True
                            continue

                    placements.append(
                        Placement(
                            item_version_id=item.item_version_id,
                            section_key=section.key,
                            block_key=block.key,
                            page=page_ref,
                            row=band_top
                            + block_rows
                            + (MASTHEAD_ROWS if with_masthead else 0),
                            col=col,
                            col_span=span,
                            row_span=used,
                            lines=used,
                            block_start=cursor,
                            block_end=cursor + taken - 1,
                        )
                    )
                    if masthead_page is None:
                        masthead_page = page_ref
                    cursor += taken
                    block_rows += used
                    band_height = max(band_height, block_rows)
                    paper_started = True
                    placed_any = True
                    if cursor < len(rows):
                        # The story continues on the next page, in the same
                        # column span, at the top.
                        page_no += 1
                        band_top = band_height = block_rows = 0
                        band_closed = True
            col += span

        if placed_any:
            page_count += page_no

    return LayoutPlan(
        placements=tuple(_number_parts(placements)),
        page_count=page_count,
        dropped=tuple(dropped),
    )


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
        ("two_up", (GRID_COLUMNS,) + (6,) * (block_count - 1)),
        ("three_up", (GRID_COLUMNS,) + (4,) * (block_count - 1)),
    )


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
