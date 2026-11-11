"""What one item costs on a page: rows, runs and the plate (composer-design §11).

Measurement is the composer's most-repeated work: every arrangement candidate
asks the same item for the same rows at the same span. Here it is one pure
function of (item, span, role, geometry, type spec), and `Measurer` holds the
answers for the duration of one solve, so a candidate is scored on numbers that
were computed once.

Nothing in this module knows about pages, sections or candidates. It answers
"how tall is this at this width", and the walk in `layout.py` decides where that
goes. Three rules from the page contract are enforced here because they are
decisions about drawing, not about placing:

- a body picture prints by size class (a rule, a small picture, or a plate
  across the measure), and its box is charged in rows (`page-contract §6`);
- a brief and a rail entry are *bounded*: the text is clipped to the printed
  budget and the clipped strings travel with the placement, so the renderer
  prints exactly what was charged (`page-contract §3`);
- the item's own picture is the story's plate, charged once on its first part.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field, replace

from app.composition.facets import Facets
from app.composition.page_contract import (
    BODY_PX,
    BRIEF_SOURCE_ROWS,
    FIGURE_MAX_ROWS,
    ROLE_TYPE_PX,
    RULE_WIDTH_FRACTION,
    SMALL_MAX_ROWS,
    brief_headline,
    brief_text,
    figure_kind,
    image_size,
    text_columns,
)
from app.composition.sheet import PageGeometry
from app.composition.typography import TypeSpec, clip_to_lines, lines_of

# A story sets its body text in columns, not in one wide measure: a newspaper
# line is short enough for the eye to return. `text_columns` owns the count and
# the minimum measure that decides it; the renderer calls the same function.

# Every picture spans its story at a landscape ratio, as a newspaper prints a
# cut across the measure: the first is the plate above the text, the rest break
# the columns where they fall. A portrait source is cropped to the box, so the
# plate never letterboxes into a thin strip.
LEAD_ASPECT = (3, 2)
FRONT_PLATE_ASPECT = (3, 2)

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

# Compact briefs sum their drawn pixels once, then round up to page rows.
# display.brief.compact selects the matching CSS; older editions keep their
# original drawing. The last micro line is reserved for an inside-page pointer.
BRIEF_HEADLINE_LEADING_PX = 16
BRIEF_BODY_LEADING_PX = 19
BRIEF_MICRO_LEADING_PX = 15
BRIEF_GAP_PX = 4
BRIEF_CLEARANCE_PX = 8

BLOCK_STYLES = frozenset({"lead", "story", "brief", "rail", "panel"})

# A block that groups one media kind draws it as pictures, never as story text.
PANEL_MEDIA = frozenset({"video", "audio"})

# A list is set inside the column with a 20px hanging indent (`pl-5`), so its
# lines break 20px earlier than the column's own measure.
LIST_INDENT_PX = 20

# A subhead carries a row of clearance above it (`mt-3` in Blocks.svelte), so a
# story with section titles is not one long wall of type.
HEADING_GAP_UNITS = 2


_TEXT_BLOCKS = frozenset({"paragraph", "heading", "quote", "code"})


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
    # The item's type, which decides its default look when a block names none.
    item_type: str = "article"
    # The one typed view a look draws (ADR-0039 §4). Built once by the compose
    # service and frozen on the placement, so the measure step and the page
    # read the same strings.
    facets: Facets | None = None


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


@dataclass(frozen=True, slots=True)
class Role:
    """The type a block prints, which is the type the composer measures.

    `name` is the role's own key, so a role can say what it is without a caller
    comparing object identity (design §15 T1). Two roles with the same name are
    the same role; a constructed equal value still answers with its name.
    """

    name: str = field(default="story", compare=False)
    title_px: int = 22
    title_leading: float = 1.12
    plate_aspect: tuple[int, int] = LEAD_ASPECT
    kicker: bool = False
    deck: bool = True
    byline: bool = True


# The closed set of roles. `story` is the default a block falls back to.
ROLES: dict[str, Role] = {
    "lead": Role(
        name="lead",
        title_px=ROLE_TYPE_PX["lead"],
        title_leading=1.04,
        plate_aspect=FRONT_PLATE_ASPECT,
        kicker=True,
    ),
    "story": Role(name="story", title_px=ROLE_TYPE_PX["story"]),
    "brief": Role(
        name="brief", title_px=ROLE_TYPE_PX["brief"], title_leading=1.2, deck=False, byline=False
    ),
    "rail": Role(
        name="rail", title_px=ROLE_TYPE_PX["rail"], title_leading=1.2, deck=False, byline=False
    ),
    "panel": Role(
        name="panel", title_px=ROLE_TYPE_PX["panel"], title_leading=1.2, deck=False, byline=False
    ),
}


def role_name(role: Role) -> str:
    """The name of the reading unit a Role object stands for.

    The composer stores this on the placement, so the checker, the CLI and the
    renderer read the unit the composer measured instead of re-deriving it from
    an authored style that may not exist (the paper's opening block is a lead
    by position, not by authoring).

    Name-keyed: a role that knows its name answers with it, and a role
    constructed by hand is matched by value, so an equal role is never renamed
    (`test_roles_are_name_keyed`).
    """
    if ROLES.get(role.name) == role:
        return role.name
    for name, known in ROLES.items():
        if known == role:
            return name
    return role.name if role.name in ROLES else "story"


def role_of(style: str | None, span: int) -> Role:
    """The role a block prints at, from its authored style or its span.

    An unauthored block is a brief when it is narrow enough to be a rail entry,
    and a story otherwise. The renderer derives the same role from the layout
    frozen with the edition, so both sides set the same type.
    """
    if style in ROLES:
        return ROLES[style]
    return ROLES["brief"] if span <= RAIL_SPAN else ROLES["story"]


# --- Measuring -------------------------------------------------------------


def column_px(block_px: int, columns: int, gutter_px: int) -> int:
    """Text width of one column inside a block that sets `columns` columns.

    The page contract's `column_px_of` owns the span arithmetic; this helper is
    the same rule at the block level, which is what the measurer already has.
    """
    if columns <= 1:
        return block_px
    return max(1, (block_px - (columns - 1) * gutter_px) // columns)


def picture_rows(width_px: int, aspect: tuple[int, int], leading_px: int) -> int:
    """Rows a reserved picture box needs. The box keeps the source ratio."""
    wide, tall = aspect
    height = (width_px * tall + wide - 1) // wide
    return max(1, (height + leading_px - 1) // leading_px)


def rows_of(
    item: BlockItem,
    span: int,
    geometry: PageGeometry,
    spec: TypeSpec,
    *,
    columns: int | None = None,
    role: Role = ROLES["story"],
) -> tuple[int, ...]:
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
        return (max(1, -(-pixels // spec.leading_px)) + source_rows,)
    count = text_columns(span) if columns is None else columns
    inner_px = column_px(block_px, count, geometry.gutter_px)
    leading = spec.leading_px
    blocks = item.blocks or ((item.text,) if item.text else ())
    if not blocks:
        return (1,)
    return measure_rows(
        blocks,
        item=item,
        geometry=geometry,
        spec=spec,
        block_px=block_px,
        column_px=inner_px,
        leading=leading,
        columns=count,
        role=role,
    )


def measure_rows(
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
) -> tuple[int, ...]:
    """The rows of a body that is not empty, from the running column-line total.

    Each block is measured in pixels (lines x leading plus the spacing the
    renderer draws), then converted to rows on a running total; see `rows_of`
    for why the conversion runs once, not per block.
    """
    narrow = replace(spec, column_px=column_px)
    wide = replace(spec, column_px=block_px)
    # The item's own picture is the story's plate: charged once, on the first
    # block, so a continuation does not pay for it again and part 1 always
    # carries it, wherever the matching body block falls.
    plate_url = cover_plate(item, columns=columns, role=role)
    plate_units = 0
    if plate_url:
        plate_units = picture_rows(block_px, role.plate_aspect, leading) * columns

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
            printed = picture(block, measure_px=block_px, column_px=column_px, leading=leading)
            if printed.spans:
                # The text above ends on a row boundary, the picture takes
                # whole rows of its own, and the text below starts fresh.
                boundary = -(-taken // columns) * columns
                rows.append(max(0, boundary // columns - previous) + printed.rows)
                taken = boundary + printed.rows * columns
                previous = taken // columns
            else:
                # A rule or a small picture prints inside one column, at its
                # own size, so it costs its drawn height in that column.
                emit(printed.rows)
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

    return tuple(rows)


@dataclass(frozen=True, slots=True)
class PrintedPicture:
    """How a body picture prints, and what it costs (docs/page-contract.md §6)."""

    kind: str
    rows: int
    spans: bool


def _picture_px(width_px: int, aspect: tuple[int, int]) -> int:
    """Height of a reserved picture box, keeping the source ratio."""
    wide, tall = aspect
    return (width_px * tall + wide - 1) // wide


def picture(
    block: Mapping[str, object],
    *,
    measure_px: int,
    column_px: int,
    leading: int,
) -> PrintedPicture:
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
        return PrintedPicture(kind, max(1, -(-height // leading)), True)
    if size is None:
        return PrintedPicture(kind, 1, False)
    width, tall = size
    if kind == "rule":
        drawn = min(max(1, int(column_px * RULE_WIDTH_FRACTION)), width)
    else:
        drawn = min(width, column_px)
    height = max(1, drawn * tall // width)
    if kind == "small":
        height = min(height, SMALL_MAX_ROWS * leading)
    return PrintedPicture(kind, max(1, -(-height // leading)), False)


def cover_plate(item: BlockItem, *, columns: int, role: Role) -> str | None:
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


def part_runs(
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
    inner_px = column_px(measure_px, columns, geometry.gutter_px)
    leading = spec.leading_px
    show_plate = cover_plate(item, columns=columns, role=role)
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
        printed = picture(block, measure_px=measure_px, column_px=inner_px, leading=leading)
        if printed.spans:
            if run_start is not None:
                runs.append({"kind": "text", "from": run_start, "to": index - 1})
                run_start = None
            runs.append({"kind": "figure", "block": index, "rows": printed.rows})
        else:
            runs.append({"kind": "inline", "block": index, "rows": printed.rows})
    if run_start is not None:
        runs.append({"kind": "text", "from": run_start, "to": last})
    return _drawable(runs)


def _drawable(
    runs: list[dict[str, object]],
) -> list[dict[str, object]]:
    """An inline picture needs text around it, and a part can hold it alone.

    The reader draws an ``inline`` run inside the column flow of a text run: that
    is what "a small picture inside a column" means. A part whose whole content is
    one picture — a banner that opens the story, a divider beside nothing — has no
    text run, so the renderer had nothing to attach the picture to and drew
    nothing. Two banners in one edition were charged a row each and printed
    nowhere, which no total can show. Such a run prints as a figure instead: the
    same measured rows, drawn standalone.
    """
    spans = [
        (int(str(run["from"])), int(str(run["to"])))
        for run in runs
        if run.get("kind") == "text" and "from" in run and "to" in run
    ]
    repaired: list[dict[str, object]] = []
    for run in runs:
        if run.get("kind") != "inline":
            repaired.append(run)
            continue
        index = int(str(run["block"]))
        if any(start <= index <= end for start, end in spans):
            repaired.append(run)
            continue
        repaired.append({**run, "kind": "figure"})
    return repaired


def reading_unit(
    item: BlockItem,
    role: Role,
    span: int,
    geometry: PageGeometry,
    type_spec: TypeSpec,
) -> tuple[BlockItem, dict[str, object]]:
    """The item as a reading unit prints, and what the renderer must draw.

    A brief and a rail entry are *bounded*: the contract gives them a headline
    of two lines and four lines of body, set at the ladder's 13 px step in the
    italic cut of the body face, so the composer clips the text to that budget
    and measures the clipped text in the face it prints. The clipped strings
    travel with the placement (`display.brief`), which is how the renderer
    prints exactly what was charged instead of applying a second, drifting
    rule of its own.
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
    # face and size: the renderer draws the same one, and an italic advance is
    # not a roman advance (docs/in-brief-rail-design.md).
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


class Measurer:
    """One solve's measurements, computed once per (item, span, role).

    A candidate asks for the same item many times: once per arrangement of its
    section, and once more when the winner is laid out for real. Without this
    cache the solve re-breaks every line of every story for every candidate
    (measured at ~50% of a solve's wall time, TASK-DK0072).
    """

    def __init__(self, geometry: PageGeometry, spec: TypeSpec) -> None:
        self.geometry = geometry
        self.spec = spec
        # The key carries the picture, not just the id: the walk may measure the
        # same item twice, once with its plate and once without it, to keep the
        # paper's first page (TASK-DK0072).
        self._units: dict[
            tuple[uuid.UUID, str, int, str | None], tuple[BlockItem, dict[str, object]]
        ] = {}
        self._rows: dict[tuple[uuid.UUID, str, int, str | None], tuple[int, ...]] = {}
        self._runs: dict[
            tuple[uuid.UUID, str, int, str | None, int, int], tuple[dict[str, object], ...]
        ] = {}
        self._plates: dict[tuple[uuid.UUID, str, int, str | None], bool] = {}

    def unit(self, item: BlockItem, role: Role, span: int) -> tuple[BlockItem, dict[str, object]]:
        key = (item.item_version_id, role_name(role), span, item.image_url)
        cached = self._units.get(key)
        if cached is None:
            cached = reading_unit(item, role, span, self.geometry, self.spec)
            self._units[key] = cached
        return cached

    def rows(self, item: BlockItem, span: int, role: Role) -> tuple[int, ...]:
        measured, _ = self.unit(item, role, span)
        key = (item.item_version_id, role_name(role), span, item.image_url)
        cached = self._rows.get(key)
        if cached is None:
            cached = rows_of(measured, span, self.geometry, self.spec, role=role)
            self._rows[key] = cached
        return cached

    def runs(
        self, item: BlockItem, start: int, end: int, span: int, role: Role
    ) -> list[dict[str, object]]:
        key = (item.item_version_id, role_name(role), span, item.image_url, start, end)
        cached = self._runs.get(key)
        if cached is None:
            measured, _ = self.unit(item, role, span)
            cached = tuple(
                part_runs(
                    measured,
                    start,
                    end,
                    span=span,
                    columns=text_columns(span),
                    geometry=self.geometry,
                    spec=self.spec,
                    role=role,
                )
            )
            self._runs[key] = cached
        # A list, not the cached tuple: `display` is stored as JSON and read by
        # callers that expect an array.
        return [dict(run) for run in cached]

    def plate(self, item: BlockItem, span: int, role: Role) -> bool:
        key = (item.item_version_id, role_name(role), span, item.image_url)
        cached = self._plates.get(key)
        if cached is None:
            measured, _ = self.unit(item, role, span)
            cached = cover_plate(measured, columns=text_columns(span), role=role) is not None
            self._plates[key] = cached
        return cached

    def display(self, item: BlockItem, role: Role, span: int) -> dict[str, object]:
        """What the placement stores about this unit: the brief, or nothing."""
        return dict(self.unit(item, role, span)[1])


__all__ = [
    "BLOCK_STYLES",
    "PANEL_MEDIA",
    "RAIL_SPAN",
    "ROLES",
    "BlockItem",
    "Measurer",
    "Role",
    "column_px",
    "cover_plate",
    "item_blocks",
    "item_text",
    "part_runs",
    "picture",
    "picture_rows",
    "role_name",
    "role_of",
    "rows_of",
]
