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
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.composition.arrange import (
    CUT_MOVED_FOR_SPACE,
    CUT_UNPLACEABLE,
    Block,
    BlockSpec,
    Cut,
    LayoutPlan,
    Section,
    blocks_of,
    candidates,
    geometry_from_layout,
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
    picture_rows,
    role_name,
    role_of,
    rows_of,
)
from app.composition.page_contract import (
    FURNITURE_ROWS_MAX,
    GRID_COLUMNS,
    JUMP_ROWS,
    MASTHEAD_ROWS,
    PANEL_FOOTER_ROWS,
    PANEL_HEADER_ROWS,
    SECTION_BAND_ROWS,
    SHARED_LABEL_ROWS,
    STRIP_ROWS,
    PageContractError,
    PageSnapshot,
    PlacementRow,
    check,
    min_reading_span,
    text_columns,
)
from app.composition.sheet import (
    PAGE_SIZES_MM,
    Cursor,
    Margins,
    PageGeometry,
    Paper,
    Part,
    Placement,
    letter_for,
)
from app.composition.typography import TypeSpec, lines_of

# What a brief block opens with, above its first entry: the department name in
# the two rows the composer reserves there (docs/page-contract.md §6).
BLOCK_LABEL = "In Brief"


# --- Fitting ---------------------------------------------------------------


def _fit(rows: Sequence[int], start: int, room: int) -> tuple[int, int]:
    """How many whole blocks fit in `room` rows, and how many rows they take."""
    taken = used = 0
    for needed in rows[start:]:
        if used + needed > room:
            break
        taken += 1
        used += needed
    return taken, used


def _fit_part(rows: Sequence[int], start: int, room: int) -> tuple[int, int, int]:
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


def _without_plate(item: BlockItem) -> BlockItem:
    """The item as it prints when its picture is dropped to save the page.

    The paper's first page is a shop window: it is better to print the lead's
    headline, deck and opening without its picture than to spend the whole front
    page on nothing because the picture's box pushed the opening unit one row
    past the nameplate (TASK-DK0072). The picture stays in the body, so the story
    still carries it inside.
    """
    if item.image_url is None:
        return item
    blocks = tuple(
        block
        for block in item.blocks
        if not (isinstance(block, Mapping) and block.get("url") == item.image_url)
    )
    return replace(item, image_url=None, blocks=blocks)


# --- The walk --------------------------------------------------------------


class _Walk:
    """One paper being filled: the page cursor, what it holds, and what it cut.

    The page is a value (`Paper`), so a placement that does not fit is a state
    nobody keeps. The accumulator is per-walk; `fork` copies it so a candidate
    can be laid out and thrown away without touching the winner.
    """

    __slots__ = (
        "cuts",
        "dropped",
        "geometry",
        "leading",
        "max_rows",
        "measurer",
        "paper",
        "placed",
        "spec",
        "stopped",
    )

    def __init__(
        self,
        *,
        paper: Paper,
        geometry: PageGeometry,
        spec: TypeSpec,
        measurer: Measurer,
        placed: list[Placement] | None = None,
        cuts: list[Cut] | None = None,
        dropped: list[uuid.UUID] | None = None,
        stopped: set[tuple[uuid.UUID, str]] | None = None,
    ) -> None:
        self.paper = paper
        self.geometry = geometry
        self.spec = spec
        self.leading = spec.leading_px
        self.max_rows = geometry.rows_per_page(self.leading)
        self.measurer = measurer
        self.placed = list(placed or ())
        self.cuts = list(cuts or ())
        self.dropped = list(dropped or ())
        self.stopped = set(stopped or ())

    def fork(self) -> _Walk:
        return _Walk(
            paper=self.paper,
            geometry=self.geometry,
            spec=self.spec,
            measurer=self.measurer,
            placed=self.placed,
            cuts=self.cuts,
            dropped=self.dropped,
            stopped=self.stopped,
        )

    # --- recording ---------------------------------------------------------

    def cut(self, item: BlockItem, code: str, *, partial: bool = False, **params: object) -> None:
        """Record why an item (or the rest of one) did not print."""
        reason: dict[str, object] = dict(params)
        if partial:
            reason["partial"] = True
        self.cuts.append(Cut(item_version_id=item.item_version_id, code=code, params=reason))
        if not partial and item.item_version_id not in self.dropped:
            self.dropped.append(item.item_version_id)

    def retract(self, item: BlockItem, block_key: str) -> None:
        """Give back every part this item already printed in this block."""
        self.placed = [
            placement
            for placement in self.placed
            if (placement.item_version_id, placement.block_key) != (item.item_version_id, block_key)
        ]
        self.stopped.discard((item.item_version_id, block_key))

    def print_unit(
        self,
        *,
        item: BlockItem,
        section: Section,
        block: Block,
        cursor: int,
        taken: int,
        used: int,
        jump: int,
        span: int,
        role: Role,
        label_rows: int,
        display: Mapping[str, object],
    ) -> Placement:
        """Print one reading unit at the cursor, and advance the page."""
        placement = Placement(
            item_version_id=item.item_version_id,
            section_key=section.key,
            block_key=block.key,
            page=self.paper.page.ref,
            row=self.paper.grid_row(label_rows),
            # A continuation starts at column 0 and takes the full width; the
            # contract refuses anything else.
            col=0 if cursor > 0 else self.paper.page.col,
            col_span=span,
            row_span=used + jump,
            lines=used + jump,
            block_start=cursor,
            block_end=cursor + taken - 1,
            # The reading unit travels in `display`: the `role` column is the
            # drawing role the schema allows (main, filler, pull_quote), not the
            # unit.
            display={
                **display,
                **({"label": BLOCK_LABEL} if label_rows else {}),
                "unit": role_name(role),
                "plate": self.measurer.plate(item, span, role),
                "runs": self.measurer.runs(item, cursor, cursor + taken - 1, span, role),
            },
        )
        self.placed.append(placement)
        self.paper = self.paper.advance(used + jump, label_rows=label_rows)
        return placement


def _drain_parts(walk: _Walk, parts: Sequence[Part], *, section: Section) -> None:
    """Print each deferred part on the pages it needs (ADR-0019).

    A story finishes inside the paper: the tail takes the next page of its
    section, at the full width, and keeps taking pages until the text ends. A
    tail never shares a band: it prints from column 0 at full width, so it starts
    on a page of its own. The only bound is the paper's ceiling; there the part
    stops, and the page it printed on is marked truncated so the reader is told
    rather than the text simply ending.
    """
    for part in parts:
        at = part.cursor
        while at < len(part.rows):
            opened = walk.paper.new_page()
            if opened is None:
                walk.stopped.add((part.item.item_version_id, part.block_key))
                walk.cut(
                    part.item,
                    CUT_MOVED_FOR_SPACE,
                    section=part.section_key,
                    block=part.block_key,
                    partial=True,
                )
                break
            walk.paper = opened
            room = walk.paper.room(walk.geometry, walk.leading)
            taken, used, jump = _fit_part(part.rows, at, room)
            if taken == 0:
                # Not a page's fault: no page could hold this block, so the
                # story is retracted whole (ADR-0016) rather than printed in
                # part.
                walk.retract(part.item, part.block_key)
                walk.cut(
                    part.item,
                    CUT_UNPLACEABLE,
                    section=part.section_key,
                    block=part.block_key,
                )
                break
            walk.print_unit(
                item=part.item,
                section=section,
                block=Block(key=part.block_key),
                cursor=at,
                taken=taken,
                used=used,
                jump=jump,
                span=part.span,
                role=part.role,
                label_rows=0,
                display=part.display,
            )
            at += taken


def _place_panel(
    walk: _Walk,
    block: Block,
    *,
    section: Section,
    span: int,
) -> None:
    """Print a media panel across the sheet, one panel page at a time.

    A block's room is what its own band leaves: siblings beside it in the same
    band stand in other columns. The panel continues whole on the next page,
    header and all: a tile is never cut in half (ADR-0017).
    """
    across = 3 if span >= 9 else 2
    tile_span = max(1, span // across)
    ratio = (3, 2) if block.media == "video" else (1, 1)
    tile_rows = picture_rows(walk.geometry.span_px(tile_span), ratio, walk.leading)
    items = list(block.items)
    index = 0
    while index < len(items):
        room = walk.paper.room(walk.geometry, walk.leading, label_rows=PANEL_HEADER_ROWS)
        fits = (room - PANEL_FOOTER_ROWS) // tile_rows
        if fits < 1:
            opened = walk.paper.new_page()
            if opened is None:
                for tile in items[index:]:
                    walk.cut(
                        tile,
                        CUT_MOVED_FOR_SPACE,
                        section=section.key,
                        block=block.key,
                        reason="ceiling",
                    )
                return
            walk.paper = opened
            continue
        take = min(len(items) - index, fits * across)
        base = walk.paper.grid_row(PANEL_HEADER_ROWS)
        for offset, tile in enumerate(items[index : index + take]):
            grid_row, grid_col = divmod(offset, across)
            walk.placed.append(
                Placement(
                    item_version_id=tile.item_version_id,
                    section_key=section.key,
                    block_key=block.key,
                    page=walk.paper.page.ref,
                    row=base + grid_row * tile_rows,
                    col=walk.paper.page.col + grid_col * tile_span,
                    col_span=tile_span,
                    row_span=tile_rows,
                    lines=tile_rows,
                    role="tile",
                )
            )
        rows_taken = (take + across - 1) // across
        footer = PANEL_FOOTER_ROWS if index + take >= len(items) else 0
        walk.paper = walk.paper.advance(PANEL_HEADER_ROWS + rows_taken * tile_rows + footer)
        index += take


def _place_story(
    walk: _Walk,
    block: Block,
    *,
    section: Section,
    span: int,
    role: Role,
    deferred: list[Part],
) -> list[Part]:
    """Print a text block's items, one reading unit at a time.

    A brief and a pointer are atomic: one block, one part. A story may print one
    page and one jump; the rest is appended to `deferred` for the section drain,
    and a preceding item's tail is drained before the next item starts, so a
    newspaper never interleaves two stories page by page (ADR-0019).
    """
    # A continuation takes the full page width, from the first column: the page
    # it lands on is the story's alone, and a wider column is the measure a
    # floated cut needs beside it to read.
    cont_span = max(span, walk.geometry.columns)

    for index, item in enumerate(block.items):
        # The lead is one item: the one that opens the paper. Its siblings in
        # the same block print as ordinary stories.
        item_role = role if not (role is ROLES["lead"] and index > 0) else ROLES["story"]
        waiting = [part for part in deferred if part.block_key == block.key]
        if waiting:
            # The previous item in this block ran onto another page. A block
            # beside it still shares the band: that tail waits for the section
            # drain.
            deferred = [part for part in deferred if part.block_key != block.key]
            _drain_parts(walk, waiting, section=section)
            opened = walk.paper.new_page()
            if opened is None:
                # The previous item's tail consumed the paper's ceiling: there
                # is no page left for this item. It is cut, not printed.
                walk.cut(
                    item,
                    CUT_MOVED_FOR_SPACE,
                    section=section.key,
                    block=block.key,
                    reason="ceiling",
                )
                continue
            walk.paper = opened

        measured, display = walk.measurer.unit(item, item_role, span)
        rows = walk.measurer.rows(measured, span, item_role)
        cont_rows = (
            rows if cont_span == span else walk.measurer.rows(measured, cont_span, item_role)
        )
        cursor = 0
        stripped = False
        while cursor < len(rows):
            # Name the brief group where it opens a band — but not if that
            # label would push the page's first placement past the furniture
            # budget, which is what happens when a section band is already the
            # page's head (page-contract §7, TASK-DK0072).
            page = walk.paper.page
            group_starts = cursor == 0 and (index == 0 or page.band_row == 0)
            label_fits = page.committed or (page.band_top + SHARED_LABEL_ROWS <= FURNITURE_ROWS_MAX)
            label_rows = (
                SHARED_LABEL_ROWS
                if group_starts
                and label_fits
                and not page.section_label
                and item_role in (ROLES["brief"], ROLES["rail"])
                else 0
            )
            part_span, part_rows = (span, rows) if cursor == 0 else (cont_span, cont_rows)
            room = walk.paper.room(walk.geometry, walk.leading, label_rows=label_rows)
            taken, used, jump = _fit_part(part_rows, cursor, room)
            if taken == 0:
                if (
                    not stripped
                    and not walk.paper.pages
                    and walk.measurer.plate(measured, span, item_role)
                ):
                    # The paper's first page keeps its nameplate: drop the
                    # picture rather than the front page (TASK-DK0072).
                    measured = _without_plate(measured)
                    display = walk.measurer.display(measured, item_role, span)
                    rows = walk.measurer.rows(measured, span, item_role)
                    cont_rows = (
                        rows
                        if cont_span == span
                        else walk.measurer.rows(measured, cont_span, item_role)
                    )
                    stripped = True
                    continue
                if not walk.paper.pages:
                    # The paper's first page is the paper: it is not abandoned.
                    # An opening unit that cannot start there is cut for space,
                    # and the next block takes the front page (TASK-DK0072).
                    walk.cut(
                        item,
                        CUT_MOVED_FOR_SPACE,
                        section=section.key,
                        block=block.key,
                        reason="front_page",
                    )
                    break
                if part_rows[cursor] > walk.max_rows:
                    # Not a page's fault: no page could hold this block. A story
                    # whose earlier parts printed is retracted whole (ADR-0016).
                    if cursor > 0:
                        walk.retract(item, block.key)
                    walk.cut(item, CUT_UNPLACEABLE, section=section.key, block=block.key)
                    break
                opened = walk.paper.new_page()
                if opened is None:
                    walk.cut(
                        item,
                        CUT_MOVED_FOR_SPACE,
                        section=section.key,
                        block=block.key,
                        reason="ceiling",
                    )
                    break
                walk.paper = opened
                continue

            walk.print_unit(
                item=measured,
                section=section,
                block=block,
                cursor=cursor,
                taken=taken,
                used=used,
                jump=jump,
                span=part_span,
                role=item_role,
                label_rows=label_rows,
                display=display,
            )
            cursor += taken
            if cursor < len(rows):
                # The rest of this story needs pages of its own. It runs before
                # the next item that needs a fresh page (see the top of the item
                # loop), so one story finishes before the next one starts.
                deferred.append(
                    Part(
                        item=measured,
                        section_key=section.key,
                        block_key=block.key,
                        span=cont_span,
                        rows=tuple(cont_rows),
                        cursor=cursor,
                        role=item_role,
                        display=dict(display),
                    )
                )
                break
    return deferred


def _walk_section(
    walk: _Walk, section: Section, pattern: Sequence[int], *, opens_paper: bool
) -> _Walk:
    """Place one section on the paper, in its authored block order.

    The walk works on a fork, so the caller gets the section's paper back and
    never loses the one it had: a section that does not fit its budget is laid
    out again without the caller unwinding anything.
    """
    walk = walk.fork()
    if not any(block.items for block in section.blocks):
        # Nothing to print: leave the sheet where it is for the next section
        # rather than charging it for a band nobody sees.
        return walk

    started = walk.paper.start_section(letter_for(walk.paper.printed), walk.geometry, walk.leading)
    if started is None:
        for block in section.blocks:
            for item in block.items:
                walk.cut(
                    item,
                    CUT_MOVED_FOR_SPACE,
                    section=section.key,
                    block=block.key,
                    reason="ceiling",
                )
        return walk
    walk.paper = started

    narrowest = min_reading_span(
        walk.spec,
        content_width_px=walk.geometry.content_width_px,
        columns=walk.geometry.columns,
        gutter_px=walk.geometry.gutter_px,
    )
    deferred: list[Part] = []
    for block_index, (block, authored_span) in enumerate(zip(section.blocks, pattern, strict=True)):
        if not block.items:
            continue
        span = max(authored_span, narrowest)
        if walk.paper.page.col + span > walk.geometry.columns:
            walk.paper = walk.paper.next_band()
        walk.paper = walk.paper.new_block()
        style = block.style or ("lead" if opens_paper and block_index == 0 else None)
        role = role_of(style, span)
        if block.media in PANEL_MEDIA:
            _place_panel(walk, block, section=section, span=span)
        else:
            deferred = _place_story(
                walk,
                block,
                section=section,
                span=span,
                role=role,
                deferred=deferred,
            )
        walk.paper = walk.paper.move_col(span)

    if deferred:
        _drain_parts(walk, deferred, section=section)
    return walk


def _fit_section(
    walk: _Walk, section: Section, pattern: Sequence[int], *, opens_paper: bool
) -> _Walk:
    """Lay one section out inside the pages it was given §9.

    `Section.pages` is a budget, not a label: a section may start new reading
    units on that many pages, and the rest of it is cut for space. Two kinds of
    page do not count against it, and neither is the section's to spend:

    - a page it only shares with the section above (ADR-0018), because it borrows
      rather than spends;
    - a page a story continues onto (ADR-0019), because a story finishes inside
      the paper and its ink is the story's, not the section's greed. So a long
      lead keeps its continuation pages and the briefs beside it still print.

    What gives way is the weakest item, and the layout says which that is: order
    is the only priority lever, so the last block sheds before the first, and
    the last item in a block before the first. The item that opens the section
    is never shed.
    """
    budget = section.pages
    if budget is None or not any(block.items for block in section.blocks):
        return _walk_section(walk, section, pattern, opens_paper=opens_paper)

    squeeze = _squeeze_order(section)
    shed: list[tuple[int, int]] = []
    start = len(walk.placed)
    while True:
        paper = _walk_section(walk, _without(section, shed), pattern, opens_paper=opens_paper)
        over = _over_budget(paper.placed[start:], budget)
        if over == 0 or not squeeze:
            break
        # Every item that could not start a page names one item to give up. They
        # come off in squeeze order, so the ones that did not fit are the ones
        # that go, and one walk usually settles it.
        take = min(over, len(squeeze))
        shed.extend(squeeze[:take])
        squeeze = squeeze[take:]

    for block_index, item_index in shed:
        block = section.blocks[block_index]
        paper.cut(
            block.items[item_index],
            CUT_MOVED_FOR_SPACE,
            section=section.key,
            block=block.key,
            reason="budget",
        )
    return paper


def _over_budget(placements: Sequence[Placement], budget: int) -> int:
    """How many reading units start on a page past the section's budget.

    A section spends a page by starting something on it: a story's first part, a
    brief, a panel tile. A story's continuation has a body-block cursor above
    zero, so its page is the story's own and is not counted (ADR-0019); a page
    the section only shares with the one above costs nothing either, because
    sharing it starts nothing new (ADR-0018).
    """
    spent: list[str] = []
    for placement in placements:
        if placement.block_start in (0, None) and placement.page not in spent:
            spent.append(placement.page)
    allowed = set(spent[:budget])
    return sum(
        1
        for placement in placements
        if placement.block_start in (0, None) and placement.page not in allowed
    )


def _squeeze_order(section: Section) -> list[tuple[int, int]]:
    """The section's items, weakest first: never the one that opens it."""
    head = next(
        ((index, 0) for index, block in enumerate(section.blocks) if block.items),
        None,
    )
    order: list[tuple[int, int]] = []
    for block_index in range(len(section.blocks) - 1, -1, -1):
        for item_index in range(len(section.blocks[block_index].items) - 1, -1, -1):
            if (block_index, item_index) != head:
                order.append((block_index, item_index))
    return order


def _without(section: Section, shed: Sequence[tuple[int, int]]) -> Section:
    """The section minus the shed items; its blocks and spans stay in place."""
    if not shed:
        return section
    drop = set(shed)
    return replace(
        section,
        blocks=tuple(
            replace(
                block,
                items=tuple(
                    item
                    for item_index, item in enumerate(block.items)
                    if (block_index, item_index) not in drop
                ),
            )
            for block_index, block in enumerate(section.blocks)
        ),
    )


# --- Plan assembly ---------------------------------------------------------


def _number_parts(
    placements: Sequence[Placement],
    stopped: set[tuple[uuid.UUID, str]],
) -> tuple[Placement, ...]:
    """Number a story's parts, hang the jump pointers, and mark a cut tail.

    Done once, after the whole paper is solved, because the number of parts is
    only known then. Parts are numbered per *placement*, not per item: a brief on
    the front page and the full story it points at are two units of the same
    item, and neither continues the other.
    """

    def unit_key(placement: Placement) -> tuple[uuid.UUID, str]:
        return (placement.item_version_id, placement.block_key)

    totals: dict[tuple[uuid.UUID, str], int] = {}
    for placement in placements:
        totals[unit_key(placement)] = totals.get(unit_key(placement), 0) + 1
    seen: dict[tuple[uuid.UUID, str], int] = {}
    numbered: list[Placement] = []
    for placement in placements:
        key = unit_key(placement)
        position = seen.get(key, 0) + 1
        seen[key] = position
        numbered.append(replace(placement, part=position, parts=totals[key]))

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
            replace(placement, continues_on_page=continues, continued_from_page=continued)
        )

    # A unit whose tail stopped at the ceiling says so on its last part, so the
    # page prints the cut rather than the story simply ending (page-contract §4).
    last_of_unit: dict[tuple[uuid.UUID, str], int] = {}
    for index, placement in enumerate(linked):
        last_of_unit[unit_key(placement)] = index
    marked = [
        replace(placement, display={**placement.display, "truncated": True})
        if unit_key(placement) in stopped and last_of_unit[unit_key(placement)] == index
        else placement
        for index, placement in enumerate(linked)
    ]

    # A brief on the front page is a pointer: the same item prints in full
    # later in the paper, so the teaser names that page (docs/page-contract.md
    # §3). The pointer is not a continuation; the brief is still one part.
    first_full_page: dict[uuid.UUID, str] = {}
    for placement in marked:
        unit = placement.display.get("unit")
        if unit in ("lead", "story") and placement.item_version_id not in first_full_page:
            first_full_page[placement.item_version_id] = placement.page
    pointed: list[Placement] = []
    for placement in marked:
        target = first_full_page.get(placement.item_version_id)
        if (
            placement.display.get("unit") in ("brief", "rail")
            and placement.continues_on_page is None
            and target is not None
            and target != placement.page
        ):
            placement = replace(placement, continues_on_page=target)
        pointed.append(placement)
    return tuple(pointed)


def _plan(walk: _Walk) -> LayoutPlan:
    return LayoutPlan(
        placements=_number_parts(walk.placed, walk.stopped),
        page_count=walk.paper.page_count,
        dropped=tuple(walk.dropped),
        cuts=tuple(walk.cuts),
    )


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


def _first_paper(*, masthead: bool) -> Paper:
    return Paper(
        page=Cursor(letter="A", number=1, content_top=MASTHEAD_ROWS if masthead else 0),
        masthead_rows=MASTHEAD_ROWS if masthead else 0,
    )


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
    for section, pattern in zip(sections, spans, strict=True):
        if len(pattern) != len(section.blocks):
            raise ValueError(f"section {section.key!r}: one span per block is required")

    walk = _Walk(
        paper=_first_paper(masthead=masthead),
        geometry=geometry,
        spec=type_spec,
        measurer=Measurer(geometry, type_spec),
    )
    for index, (section, pattern) in enumerate(zip(sections, spans, strict=True)):
        walk = _fit_section(walk, section, pattern, opens_paper=index == 0)
    plan = _plan(walk)
    _enforce_contract(plan, sections=sections, geometry=geometry, type_spec=type_spec)
    return plan


def solve(
    *,
    sections: Sequence[Section],
    geometry: PageGeometry,
    type_spec: TypeSpec,
    masthead: bool = True,
) -> LayoutPlan:
    """The best arrangement of the candidate set (docs/composer-design.md §5).

    Each section is walked once per candidate, on the sheet the previous
    section's winner left. A section's score therefore sees the state its choice
    really produces, the sheet is carried forward instead of the paper being
    rebuilt, and every item is measured once for the whole solve (TASK-DK0072).
    A candidate the contract would refuse cannot be built, not raised: the gate
    runs once, on the winner.

    Keeping content outranks a prettier page: a candidate that drops items only
    wins when every candidate drops some. A section sheds to its budget either
    way (§9), so the term now compares like with like: fewer sheds, better page.
    """
    measurer = Measurer(geometry, type_spec)
    names: list[str] = []
    walk = _Walk(
        paper=_first_paper(masthead=masthead),
        geometry=geometry,
        spec=type_spec,
        measurer=measurer,
    )
    for index, section in enumerate(sections):
        if not any(block.items for block in section.blocks):
            names.append("stack")
            continue
        best: tuple[int, int, int] | None = None
        best_walk: _Walk | None = None
        best_name = "stack"
        for candidate_index, (name, pattern) in enumerate(candidates(len(section.blocks))):
            if not honours_roles(section, pattern):
                # A block authored as a brief or a rail keeps a narrow column: a
                # rail is something beside a story, not a full-width band.
                continue
            trial = _fit_section(walk, section, pattern, opens_paper=index == 0)
            key = (
                len(trial.dropped),
                score(
                    trial.placed[len(walk.placed) :],
                    geometry=geometry,
                    type_spec=type_spec,
                    shared_page=walk.paper.page.ref if walk.paper.page.committed else None,
                    shared_bottom=(
                        walk.paper.page.content_top
                        + walk.paper.page.band_top
                        + walk.paper.page.band_height
                    ),
                ),
                candidate_index,
            )
            if best is None or key < best:
                best = key
                best_walk = trial
                best_name = name
        if best_walk is not None:
            walk = best_walk
        names.append(best_name)

    plan = replace(_plan(walk), candidate=",".join(names))
    _enforce_contract(plan, sections=sections, geometry=geometry, type_spec=type_spec)
    return plan


__all__ = [
    "BLOCK_LABEL",
    "BLOCK_STYLES",
    "CUT_MOVED_FOR_SPACE",
    "CUT_UNPLACEABLE",
    "GRID_COLUMNS",
    "JUMP_ROWS",
    "MASTHEAD_ROWS",
    "PAGE_SIZES_MM",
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
    "blocks_of",
    "candidates",
    "geometry_from_layout",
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
