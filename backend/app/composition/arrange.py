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

from app.composition.capability import fields_of, look_fields
from app.composition.heights import HEIGHTS, height_rows
from app.composition.looks import LOOK_NAMES, LOOKS, Resolution, resolve_look
from app.composition.measure import BLOCK_STYLES, PANEL_MEDIA, BlockItem
from app.composition.page_contract import GRID_COLUMNS, STRIP_ROWS
from app.composition.sheet import Margins, Note, PageGeometry, Placement
from app.composition.typography import TypeSpec
from app.composition.widths import AUTOMATIC, WIDTHS, resolve_width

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


def reason(code: str, **params: object) -> dict[str, object]:
    """A stored reason (docs/data-model.md): `{kind, code, params}`, never prose.

    Both vocabularies feed this: selection's `CutReason` codes and the walk's cut
    codes above. A reason is what the Left out page reads, so it is data, not a
    sentence written here.
    """
    return {"kind": "rule", "code": code, "params": params}


# --- Height ----------------------------------------------------------------
# `heights` owns the names, the shares and the rows they buy (ADR-0044), and is
# re-exported here because that is where the layout file is read.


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
    # The reader's own choices (design §2). `None` is a legacy layout, which
    # means "the type default, fixed" for the look and "Automatic" for the
    # width; `"auto"` is the reader choosing Automatic deliberately.
    look: str | None = None
    width: str | None = None
    # A share of the page this block may use; `None` is "the measure decides".
    height: str | None = None
    # A contents block's targets (ADR-0045): the sections it points at, in the
    # order it tries them, and the tags it keeps. Empty on every other look.
    from_sections: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    # The rows a contents block reserves whatever prints inside it (ADR-0053).
    # `None` is "the measure decides", which is every other look and every block
    # a caller builds directly. A reservation makes the block's height a layout
    # fact, so the entries can no longer change the geometry that chose them.
    reserved_rows: int | None = None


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
    # One line per quiet section, at the row it was charged (ADR-0047). Empty for
    # a paper whose sections all printed.
    notes: tuple[Note, ...] = ()


# --- Layout file -----------------------------------------------------------


@dataclass(frozen=True, slots=True)
class BlockSpec:
    """A block as authored: what it takes, how much of it and how it prints."""

    key: str
    selection: Mapping[str, object] = field(default_factory=dict)
    max_items: int | None = None
    media: str | None = None
    style: str | None = None
    look: str | None = None
    width: str | None = None
    height: str | None = None
    from_sections: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    # The reader's "Also use the archive": fill spare slots from items outside
    # the window that never printed (ADR-0059).
    allow_archive: bool = False


def _names_of(value: object) -> tuple[str, ...]:
    """The names a layout key holds, in order and without repeats.

    A hand-written layout is tolerated here and refused on save, the way a look
    and a width are: a stale paper still composes.
    """
    if not isinstance(value, list):
        return ()
    names: list[str] = []
    for entry in value:
        if isinstance(entry, str) and entry and entry not in names:
            names.append(entry)
    return tuple(names)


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
            look = entry.get("look")
            width = entry.get("width")
            height = entry.get("height")
            effective = selection if isinstance(selection, Mapping) else section
            media = effective.get("media")
            specs.append(
                BlockSpec(
                    key=key,
                    selection=effective,
                    max_items=max_items if isinstance(max_items, int) and max_items >= 0 else None,
                    media=media if isinstance(media, str) and media in PANEL_MEDIA else None,
                    style=style if isinstance(style, str) and style in BLOCK_STYLES else None,
                    # A value outside the closed set prints as if it were absent:
                    # the save path is where a bad one is refused.
                    look=look if isinstance(look, str) and look in LOOK_NAMES else None,
                    width=width if isinstance(width, str) and width in WIDTHS else None,
                    height=height if isinstance(height, str) and height in HEIGHTS else None,
                    from_sections=_names_of(entry.get("from")),
                    tags=_names_of(entry.get("tags")),
                    allow_archive=entry.get("allow_archive") is True,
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
    pinned = any(block.width not in (None, AUTOMATIC) for block in section.blocks[:2])
    if (
        len(section.blocks) >= 2
        and not pinned
        and section.blocks[0].items
        and section.blocks[0].style in (None, "lead")
        and section.blocks[1].items
        and section.blocks[1].style in ("brief", "rail")
        and tuple(pattern[:2]) != (GRID_COLUMNS - RAIL_SPAN, RAIL_SPAN)
    ):
        # A lead plus an authored rail is a layout promise, not a soft fill
        # preference. Otherwise (12,4) wins by pushing the rail toward the foot
        # while leaving two-thirds of the page beside it empty. A reader who
        # pins either width has overruled the promise, so it does not apply.
        return False
    for block, span in zip(section.blocks, pattern, strict=False):
        if block.style in ("brief", "rail") and span > RAIL_SPAN:
            return False
    return True


@dataclass(frozen=True, slots=True)
class Run:
    """A run of one block's items that print in one look, in reading order."""

    look: str
    items: tuple[BlockItem, ...]


def resolve_block(
    block: Block, span: int, *, style: str | None
) -> tuple[Resolution, tuple[Run, ...]]:
    """The look a block prints at, and the runs its items print in.

    One rule, asked twice because a look reads a block in one of two ways
    (`looks.Look.one_unit`):

    - a grid or a grouped look draws each item as one indivisible unit, so the
      block takes it only if **every** item can carry it, and the whole block
      agrees (the intersection of its items' fields);
    - a stacked look places each item on its own rows, so the block is not
      demoted by its weakest item (the union), and an item that cannot carry the
      look the block takes narrows by its own fields and prints in its own run.

    The wanted look decides which reading applies: a block that asked for a grid
    and cannot have it falls back whole (a cell cannot sit inside a list), and the
    runs of the look it fell back to still follow that look's reading.
    """
    types = [item.item_type for item in block.items]
    wanted = resolve_look(span, types, look=block.look, style=style, media=block.media)
    print_once = getattr(LOOKS.get(wanted.look), "one_unit", True)
    fields = look_fields(block.items, one_unit=print_once)
    who = (block.key, block.items, print_once)  # so a refusal names the block and the item
    resolved = resolve_look(
        span, types, look=block.look, style=style, media=block.media, fields=fields, named=who
    )
    entry = LOOKS.get(resolved.look)
    if entry is None or entry.one_unit:
        return resolved, (Run(look=resolved.look, items=block.items),)
    runs: list[Run] = []
    for item in block.items:
        own = resolve_look(
            span,
            [item.item_type],
            look=resolved.look,
            style=style,
            media=block.media,
            fields=fields_of(item),
        ).look
        if runs and runs[-1].look == own:
            runs[-1] = Run(look=own, items=(*runs[-1].items, item))
        else:
            runs.append(Run(look=own, items=(item,)))
    return resolved, tuple(runs)


def look_at(block: Block, span: int) -> str:
    """The look a block prints at one span, before the walk prints it.

    The block's own fields travel with it: the solver prices a look the material
    can carry, and the walk resolves the same pair again, so the width arithmetic
    and the printed page cannot disagree about which look they are measuring.
    """
    return resolve_block(block, span, style=block.style)[0].look


def spans_with_widths(section: Section, pattern: Sequence[int]) -> tuple[int, ...]:
    """A recipe's spans with each block's reader width in place of the recipe's.

    A width is a constraint, not a coordinate: the blocks the reader did not
    pin keep the recipe's spans, and a narrower block leaves columns that the
    next block takes when it fits (`sheet.Cursor.move_col`). The width is
    resolved against the look the block would print at that span, and the walk
    resolves the same pair again, so the two can never disagree.
    """
    spans: list[int] = []
    for block, span in zip(section.blocks, pattern, strict=True):
        resolved = resolve_width(block.width, look=look_at(block, span), style=block.style)
        spans.append(span if resolved.span is None else resolved.span)
    return tuple(spans)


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
    "HEIGHTS",
    "Block",
    "BlockSpec",
    "Cut",
    "LayoutPlan",
    "Section",
    "blocks_of",
    "candidates",
    "geometry_from_layout",
    "height_rows",
    "honours_roles",
    "pages_of",
    "score",
    "shape",
    "type_spec_from_layout",
]
