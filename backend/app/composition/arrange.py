"""What the composer decides before it walks a page: the plan, blocks, and the
arrangement objective (docs/composer-design.md §3, §5, §13).

Three kinds of thing live here, and none of them knows how a page is filled:

- **the plan's shape** — `Block`, `Section`, `LayoutPlan`, and the structured
  `Cut` a plan records when an item does not reach the paper;
- **the layout file** — reading schema 1/2/3 sections into blocks and page
  budgets, with the defaults a saved layout is allowed to omit;
- **the objective** — the fixed candidate set, the hard role rules, and one
  integer score whose weights make the soft goals lexicographic.

The walk that turns a plan into placements is `layout.py`. This module stays
pure so the objective can be tested without a paper.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.composition.measure import BLOCK_STYLES, PANEL_MEDIA, BlockItem
from app.composition.page_contract import GRID_COLUMNS, STRIP_ROWS
from app.composition.sheet import Margins, PageGeometry, Placement
from app.composition.typography import TypeSpec

# Weights, highest priority first (docs/composer-design.md §5). Each weight is
# far larger than the largest possible value of every lower goal, so the order
# is a lexicographic order in integer arithmetic.
W_FILL = 1_000_000
W_HIERARCHY = 10_000
W_RHYTHM = 100

# A rail sits beside a lead: eight columns of lead, four of rail (ADR-0024).
RAIL_SPAN = 4

# --- Cut codes -------------------------------------------------------------
# Overflow is cut, and the cut says which. `cut_moved_for_space` is the code the
# design already names (docs/composer-design.md §9, §15): the item did not fit
# the paper that day. `cut_unplaceable` is the narrower case ADR-0016 owns: one
# indivisible body block is taller than a whole page, so no page could hold it.
CUT_MOVED_FOR_SPACE = "cut_moved_for_space"
CUT_UNPLACEABLE = "cut_unplaceable"


@dataclass(frozen=True, slots=True)
class Cut:
    """One structured reason an item did not print in full.

    `params` carries the block and the part, so the Left out page and the
    reader's "why" can name them; a partial cut (`params["partial"]`) means the
    item printed at least one part and the rest was cut for space.
    """

    item_version_id: uuid.UUID
    code: str
    params: Mapping[str, object] = field(default_factory=dict)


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


@dataclass(frozen=True, slots=True)
class LayoutPlan:
    """A whole paper's placement, plus what found no room.

    `dropped` names the items with no placement at all; `cuts` says why, and
    also records a story whose tail was cut after its first part printed.
    """

    placements: tuple[Placement, ...] = ()
    page_count: int = 0
    dropped: tuple[uuid.UUID, ...] = ()
    cuts: tuple[Cut, ...] = ()
    candidate: str = ""


# --- Layout file -----------------------------------------------------------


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
        return PageGeometry(page=page if isinstance(page, str) else "a4", margin_mm=margin)
    except ValueError:
        return PageGeometry(margin_mm=margin)


# --- Candidates ------------------------------------------------------------


def candidates(block_count: int) -> tuple[tuple[str, tuple[int, ...]], ...]:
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


def honours_roles(section: Section, pattern: Sequence[int]) -> bool:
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


# --- The objective ---------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SectionShape:
    """What a score needs to know about the blocks it judged."""

    order: tuple[str, ...]
    area: Mapping[str, int]
    size: Mapping[str, tuple[int, int]]


def shape(placements: Sequence[Placement]) -> SectionShape:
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
    return SectionShape(order=tuple(order), area=area, size=size)


def score(
    placements: Sequence[Placement],
    *,
    geometry: PageGeometry,
    type_spec: TypeSpec,
    shared_page: str | None = None,
    shared_bottom: int = 0,
) -> int:
    """Lower is better. Weights make the soft goals lexicographic.

    `row` is a page row, so every page's capacity is the same number here: the
    masthead already costs the pages that carry it their rows. A page shared with
    the section before it is measured down to *its* bottom too, so a section that
    ends early in a sheet the paper already filled is not scored as if the page
    were empty below it.
    """
    if not placements:
        return 0
    leading = type_spec.leading_px
    capacity = geometry.rows_per_page(leading)
    bottoms: dict[str, int] = {}
    for placement in placements:
        bottom = placement.row + placement.row_span
        bottoms[placement.page] = max(bottoms.get(placement.page, 0), bottom)
    if shared_page is not None:
        bottoms[shared_page] = max(bottoms.get(shared_page, 0), shared_bottom)

    fill = 0
    for bottom in bottoms.values():
        fill += max(0, capacity - bottom - STRIP_ROWS)

    laid = shape(placements)
    hierarchy = sum(
        max(0, laid.area[laid.order[i]] - laid.area[laid.order[i - 1]])
        for i in range(1, len(laid.order))
    )
    rhythm = sum(
        1
        for i in range(1, len(laid.order))
        if laid.size[laid.order[i]] == laid.size[laid.order[i - 1]]
    )
    return W_FILL * fill + W_HIERARCHY * hierarchy + W_RHYTHM * rhythm


__all__ = [
    "CUT_MOVED_FOR_SPACE",
    "CUT_UNPLACEABLE",
    "Block",
    "BlockSpec",
    "Cut",
    "LayoutPlan",
    "Section",
    "blocks_of",
    "candidates",
    "geometry_from_layout",
    "honours_roles",
    "pages_of",
    "score",
    "shape",
    "type_spec_from_layout",
]
